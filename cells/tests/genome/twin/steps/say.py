import json, sys
q = json.loads(sys.stdin.readline())
print(json.dumps(q["input"].get(sys.argv[1], {"ok": True, "output": {"text": ""}}), ensure_ascii=False))
