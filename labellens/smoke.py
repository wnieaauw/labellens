"""Smoke tests that need a running process (used by run_all.sh; no API key).

    python smoke.py app      # launch the web app, check it serves the page with the chat, feedback and examples
    python smoke.py mcp      # start mcp_server.py over stdio and call check_allergens from a real MCP client
"""
import asyncio
import json
import os
import socket
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def app_smoke():
    os.environ.setdefault("LABELLENS_OFF", "snapshot")
    os.environ["LABELLENS_TRACE_DIR"] = ""
    import app
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    demo = app.build()
    demo.launch(prevent_thread_lock=True, server_port=port, quiet=True, **app.LAUNCH)
    try:
        page = urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=30)
        config = urllib.request.urlopen(f"http://127.0.0.1:{port}/config", timeout=30).read().decode()
        checks = {"page served (HTTP 200)": page.status == 200,
                  "chat, composer and profile bar present": all(x in config for x in ('"chat"', '"composer"', '"profilebar"')),
                  "thumbs up/down wired": '"like"' in config and "Dislike" in config,
                  "example chips present": "display_text" in config,
                  "demo personas present": "Demo personas" in config}
    finally:
        demo.close()
    return checks


async def _mcp():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(command=sys.executable, args=[os.path.join(HERE, "mcp_server.py")], cwd=HERE)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [t.name for t in (await session.list_tools()).tools]
            r = await session.call_tool("check_allergens", {"barcode": "016000264694", "allergens": ["peanuts"]})
            out = json.loads(r.content[0].text)
    return {"4 tools listed": sorted(tools) == ["check_allergens", "explain_additive", "lookup_product",
                                               "search_alternatives"],
            "check_allergens returns the rule's verdict": out.get("verdict") == "MAY_CONTAIN"}


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "app"
    try:
        checks = app_smoke() if what == "app" else asyncio.run(_mcp())
    except Exception as e:  # noqa: BLE001
        checks = {f"{what} started": False}
        print(f"{what}: {type(e).__name__}: {e}")
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
