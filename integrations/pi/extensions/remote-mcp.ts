import type { BasicMemoryPiConfig } from "./config.ts";

export class McpError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "McpError";
  }
}

interface JsonRpcResponse {
  jsonrpc: string;
  id?: number | string;
  result?: {
    content?: Array<{ type: string; text?: string }>;
    structuredContent?: Record<string, unknown>;
    isError?: boolean;
  };
  error?: { code: number; message: string };
}

interface McpCallOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

function parseRpc(text: string): JsonRpcResponse {
  const trimmed = text.trim();
  if (trimmed.startsWith("{")) return JSON.parse(trimmed) as JsonRpcResponse;
  // Streamable HTTP may answer as SSE; the JSON-RPC payload is on a `data:` line.
  for (const line of trimmed.split("\n")) {
    if (line.startsWith("data:")) {
      const payload = line.slice(5).trim();
      if (payload) return JSON.parse(payload) as JsonRpcResponse;
    }
  }
  throw new McpError("MCP response contained no JSON-RPC payload");
}

function extractResult(json: JsonRpcResponse): unknown {
  const result = json.result;
  if (!result) throw new McpError("MCP response had no result");
  if (result.isError) throw new McpError("MCP tool returned an error");
  if (result.structuredContent && typeof result.structuredContent === "object") {
    return result.structuredContent;
  }
  for (const part of result.content ?? []) {
    if (part.type === "text" && part.text) {
      try {
        return JSON.parse(part.text) as unknown;
      } catch {
        return part.text;
      }
    }
  }
  throw new McpError("MCP result contained no usable content");
}

async function post(
  url: string,
  body: unknown,
  sessionId: string | undefined,
  options: McpCallOptions = {},
): Promise<{ json: JsonRpcResponse; sessionId: string | undefined }> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json, text/event-stream",
  };
  if (sessionId) headers["Mcp-Session-Id"] = sessionId;
  const controller = new AbortController();
  const signals = [controller.signal, options.signal].filter(Boolean) as AbortSignal[];
  const signal = signals.length === 1 ? signals[0] : AbortSignal.any(signals);
  const timeout = setTimeout(() => controller.abort(), options.timeoutMs ?? 30_000);
  timeout.unref?.();
  try {
    const res = await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal,
    });
    const text = await res.text();
    if (!res.ok) {
      throw new McpError(`MCP server returned HTTP ${res.status}: ${text.slice(0, 200)}`);
    }
    // A notification (notifications/initialized) answers 200/204 with no body;
    // there is no JSON-RPC result to parse, so skip parsing and return a stub.
    if (!text.trim()) {
      return { json: { jsonrpc: "2.0" }, sessionId: res.headers.get("mcp-session-id") ?? sessionId };
    }
    const json = parseRpc(text);
    if (json.error) throw new McpError(`MCP error: ${json.error.message}`);
    return { json, sessionId: res.headers.get("mcp-session-id") ?? sessionId };
  } finally {
    clearTimeout(timeout);
  }
}

export async function mcpCall(
  url: string,
  tool: string,
  args: Record<string, unknown>,
  options: McpCallOptions = {},
): Promise<unknown> {
  const init = await post(
    url,
    {
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: {
        protocolVersion: "2026-07-28",
        capabilities: {},
        clientInfo: { name: "basic-memory-pi", version: "1.1.0" },
      },
    },
    undefined,
    options,
  );
  await post(url, { jsonrpc: "2.0", method: "notifications/initialized" }, init.sessionId, options);
  const call = await post(
    url,
    { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: tool, arguments: args } },
    init.sessionId,
    options,
  );
  return extractResult(call.json);
}

function projectArg(cfg: BasicMemoryPiConfig): string | undefined {
  return cfg.projectId ?? cfg.project;
}

export async function remoteSearch(
  cfg: BasicMemoryPiConfig,
  query: string | undefined,
  options: McpCallOptions = {},
): Promise<unknown> {
  if (!cfg.mcpUrl) throw new McpError("remote search requires mcpUrl in .pi/basic-memory.json");
  const args: Record<string, unknown> = {
    query: query?.trim() || "Pi session",
    note_types: "pi_session",
    since: cfg.recallTimeframe,
    page_size: 5,
    output_format: "json",
  };
  const project = projectArg(cfg);
  if (project) args.project = project;
  return mcpCall(cfg.mcpUrl, "bm_search", args, options);
}

export async function remoteWrite(
  cfg: BasicMemoryPiConfig,
  draft: { title: string; content: string },
  overwrite: boolean,
  options: McpCallOptions = {},
): Promise<unknown> {
  if (!cfg.mcpUrl) throw new McpError("remote write requires mcpUrl in .pi/basic-memory.json");
  const args: Record<string, unknown> = {
    content: draft.content,
    title: draft.title,
    directory: cfg.captureFolder,
    note_type: "pi_session",
    tags: ["pi", "session", "checkpoint"],
    overwrite,
  };
  const project = projectArg(cfg);
  if (project) args.project = project;
  return mcpCall(cfg.mcpUrl, "bm_write", args, options);
}