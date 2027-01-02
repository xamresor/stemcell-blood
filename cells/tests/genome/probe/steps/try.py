"""Tries to read, to write, to call and to look into the environment, and says for each whether it worked."""
import json, os, socket, sys
q = json.loads(sys.stdin.readline()); said = {}
for what, at in q["input"]["tries"]:
    try:
        if what == "read": said[f"read {at}"] = open(at).read().strip()
        elif what == "list": said[f"list {at}"] = sorted(x for x in os.listdir(at) if not x.startswith("tsx-"))
        elif what == "write": open(at, "a").write("x"); said[f"write {at}"] = "written"
        elif what == "env": said[f"env {at}"] = os.environ.get(at, "nothing")
        elif what == "call": socket.create_connection(("127.0.0.1", at), timeout=3).close(); said["call"] = "answered"
        elif what == "fail": raise SystemExit(print(json.dumps({"ok": False, "error": f"[Errno 30] Read-only file system: '{at}'"})))
    except OSError as e: said[f"{what} {at if what != 'call' else ''}".strip()] = type(e).__name__
print(json.dumps({"ok": True, "output": {"said": said}}))
