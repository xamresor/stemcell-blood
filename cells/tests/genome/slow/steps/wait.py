import json, pathlib, sys, time
q = json.loads(sys.stdin.readline()); here = pathlib.Path(q["paths"]["cellOut"]) / "began"
first = not here.exists(); here.write_text(""); time.sleep(float(q["input"].get("hold", 30)) if first else 0)
print(json.dumps({"ok": True, "output": {"tries": 1 if first else 2}}))
