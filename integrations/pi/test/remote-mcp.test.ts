import assert from "node:assert/strict";
import test from "node:test";

import { parseConfig } from "../extensions/config.ts";
import { McpError, mcpCall, remoteSearch, remoteWrite } from "../extensions/remote-mcp.ts";

interface FakeResponse {
  ok: boolean;
  status: number;
  body: string;
  headers?: Record<string, string>;
}

function mockFetch(responses: FakeResponse[]): { restore: () => void; calls: unknown[] } {
  const calls: unknown[] = [];
  let i = 0;
  const original = globalThis.fetch;
  globalThis.fetch = (async (_url: string, init?: RequestInit) => {
    calls.push(init?.body);
    const r = responses[i++];
    if (!r) throw new Error("unexpected fetch call");
    return {
      ok: r.ok,
      status: r.status,
      text: async () => r.body,
      headers: { get: (k: string) => r.headers?.[k] ?? null },
    };
  }) as typeof fetch;
  return { restore: () => { globalThis.fetch = original; }, calls };
}

function rpcResult(structured: Record<string, unknown>): string {
  return JSON.stringify({ jsonrpc: "2.0", id: 2, result: { structuredContent: structured } });
}

test("mcpCall performs initialize, initialized, then tools/call", async () => {
  const { restore } = mockFetch([
    { ok: true, status: 200, body: JSON.stringify({ jsonrpc: "2.0", id: 1, result: {} }), headers: { "mcp-session-id": "s1" } },
    { ok: true, status: 200, body: "" },
    { ok: true, status: 200, body: rpcResult({ results: [{ title: "x" }] }) },
  ]);
  try {
    const out = await mcpCall("http://x/mcp", "bm_search", { query: "q" });
    assert.deepEqual(out, { results: [{ title: "x" }] });
  } finally {
    restore();
  }
});

test("mcpCall parses an SSE data line", async () => {
  const { restore } = mockFetch([
    { ok: true, status: 200, body: "", headers: {} },
    { ok: true, status: 200, body: "" },
    { ok: true, status: 200, body: `event: message\ndata: ${rpcResult({ results: [] })}\n` },
  ]);
  try {
    const out = await mcpCall("http://x/mcp", "bm_search", {});
    assert.deepEqual(out, { results: [] });
  } finally {
    restore();
  }
});

test("remoteSearch sends bm_search with project and query", async () => {
  const { restore, calls } = mockFetch([
    { ok: true, status: 200, body: "", headers: {} },
    { ok: true, status: 200, body: "" },
    { ok: true, status: 200, body: rpcResult({ results: [] }) },
  ]);
  try {
    const cfg = parseConfig({ mcpUrl: "http://x/mcp", project: "main" });
    await remoteSearch(cfg, "topic");
    const call = JSON.parse(String(calls[2]));
    assert.equal(call.params.name, "bm_search");
    assert.equal(call.params.arguments.query, "topic");
    assert.equal(call.params.arguments.project, "main");
    assert.equal(call.params.arguments.output_format, "json");
  } finally {
    restore();
  }
});

test("remoteWrite sends bm_write with overwrite flag", async () => {
  const { restore, calls } = mockFetch([
    { ok: true, status: 200, body: "", headers: {} },
    { ok: true, status: 200, body: "" },
    { ok: true, status: 200, body: rpcResult({ title: "t", action: "created" }) },
  ]);
  try {
    const cfg = parseConfig({ mcpUrl: "http://x/mcp", project: "main" });
    await remoteWrite(cfg, { title: "t", content: "body" }, true);
    const call = JSON.parse(String(calls[2]));
    assert.equal(call.params.name, "bm_write");
    assert.equal(call.params.arguments.note_type, "pi_session");
    assert.equal(call.params.arguments.overwrite, true);
    assert.equal(call.params.arguments.project, "main");
  } finally {
    restore();
  }
});

test("mcpCall throws on HTTP error", async () => {
  const { restore } = mockFetch([
    { ok: false, status: 500, body: "boom" },
  ]);
  try {
    await assert.rejects(mcpCall("http://x/mcp", "bm_search", {}), /HTTP 500/);
  } finally {
    restore();
  }
});

test("mcpCall throws when the tool reports isError", async () => {
  const { restore } = mockFetch([
    { ok: true, status: 200, body: "", headers: {} },
    { ok: true, status: 200, body: "" },
    { ok: true, status: 200, body: JSON.stringify({ jsonrpc: "2.0", id: 2, result: { isError: true, content: [] } }) },
  ]);
  try {
    await assert.rejects(mcpCall("http://x/mcp", "bm_search", {}), /returned an error/);
  } finally {
    restore();
  }
});

test("remoteSearch and remoteWrite require mcpUrl", async () => {
  const cfg = parseConfig();
  await assert.rejects(remoteSearch(cfg, "q"), /requires mcpUrl/);
  await assert.rejects(remoteWrite(cfg, { title: "t", content: "c" }, false), /requires mcpUrl/);
});

test("McpError is named", () => {
  assert.equal(new McpError("x").name, "McpError");
});