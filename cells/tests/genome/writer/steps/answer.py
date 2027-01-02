import json, sys
q = json.loads(sys.stdin.readline())
r = q["input"].get("answers", {}).get(sys.argv[1], {"ok": True, "output": {"step": sys.argv[1], "asked": {k: q[k] for k in ("protocol", "runId", "messageKey", "cell", "workflow", "type", "step", "trust", "state")}}})
if isinstance(r, str): print(r); sys.exit(3)
print("a line before the answer is no trouble"); print(json.dumps(r, ensure_ascii=False))
