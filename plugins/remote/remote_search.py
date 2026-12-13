"""Remote MCP transport for the pinned upstream session-brief implementation."""
import asyncio
import json
import sys
from pathlib import Path

def endpoint():
    return json.loads(Path(__file__).with_name("remote.json").read_text())["url"]

def result_object(result):
    for value in (getattr(result, "data", None), getattr(result, "structured_content", None)):
        if isinstance(value, dict):
            if "results" in value:
                return value
            if isinstance(value.get("result"), dict):
                return value["result"]
    for part in getattr(result, "content", []):
        if getattr(part, "type", None) == "text":
            try:
                value = json.loads(part.text)
                if isinstance(value, dict) and "results" in value:
                    return value
            except (ValueError, TypeError):
                continue
    raise ValueError("Basic Memory search did not return a JSON result")

async def query(project_ref, *, note_types, filters=None, since=None):
    # A missing mapping must not silently select an unrelated local or remote project.
    if not project_ref:
        return None
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport
    import httpx2
    async def search():
        # Explicit direct connection: self-hosted endpoints commonly live on
        # a private network. Never inherit unrelated system SOCKS/HTTP proxies.
        transport = StreamableHttpTransport(endpoint(),
            httpx_client_factory=lambda **kwargs: httpx2.AsyncClient(trust_env=False, **kwargs))
        async with Client(transport) as client:
            args = dict(project=project_ref, note_types=note_types,
                        items=["note"], page=1, page_size=5, output_format="json")
            if filters is not None:
                args["filters"] = filters
            if since is not None:
                args["since"] = since
            return result_object(await client.call_tool("bm_search", args))
    try:
        return await asyncio.wait_for(search(), timeout=10)
    except Exception as exc:
        print(f"Basic Memory remote search: {type(exc).__name__}", file=sys.stderr)
        return None

def configure(hook_module):
    if Path(__file__).with_name("remote.json").is_file():
        hook_module._query = query
