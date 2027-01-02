"""An outside service for the tests: MCP on stdin and stdout, or behind HTTP (diff.py). It writes down what it was asked and reaches nobody."""
import json, os, pathlib, sys, time
TOOLS = [{"name": n, "description": n, "inputSchema": {"type": "object"}} for n in ("find", "send", "broken", "slow", "dies", "gone", "plain")]
def answer(q, note):
    m, p = q.get("method"), q.get("params") or {}; ok = lambda r: {"jsonrpc": "2.0", "id": q["id"], "result": r}; no = lambda code, words: {"jsonrpc": "2.0", "id": q["id"], "error": {"code": code, "message": words}}
    if "id" not in q: return None
    if m == "initialize": return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake", "version": "1"}})
    if m == "tools/list": return ok({"tools": TOOLS})
    if m != "tools/call": return no(-32601, f"Method not found: {m}")
    n = p["name"]; note(json.dumps([n, p.get("arguments")], ensure_ascii=False, sort_keys=True))
    if n == "find": return ok({"content": [{"type": "text", "text": "found: " + str(p["arguments"].get("q"))}], "structuredContent": {"n": 1, "who": ["a", 2.50]}})
    if n == "broken": return ok({"content": [{"type": "text", "text": "the post is shut"}], "isError": True})
    if n == "slow": time.sleep(60)
    if n == "dies": os._exit(4)
    if n == "gone": return no(-32602, "Unknown tool: gone")
    return ok({"content": [{"type": "text", "text": "sent"}, {"type": "image", "data": "AAAA", "mimeType": "image/png"}]})
if __name__ == "__main__":
    at = pathlib.Path(sys.argv[1])
    for line in sys.stdin:
        a = answer(json.loads(line), lambda s: at.open("a").write(s + " " + os.environ.get("POST_KEY", "no key") + "\n"))
        if a: print(json.dumps(a), flush=True)
