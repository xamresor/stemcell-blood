"""Writes one line into a file, which stands for the letter that has left, and then ends as the message wants it to end."""
import json, pathlib, sys, time
q = json.loads(sys.stdin.readline()); out = pathlib.Path(q["paths"]["cellOut"]); does = q["input"].get(sys.argv[1]) or "ok"; tries = out / f"{sys.argv[1]}.tries"
if sys.argv[1] == "send" and does != "before": (out / "left.txt").open("a").write(q["messageKey"] + "\n")
n = len(tries.read_text().split()) if tries.exists() else 0; tries.open("a").write("x ")
if does == "sleep": time.sleep(60)
if does == "silent": sys.stderr.write("it broke"); sys.exit(3)
if does in ("fail", "before") or (does == "first" and not n): print(json.dumps({"ok": False, "error": "no connection"})); sys.exit()
if does == "person": print(json.dumps({"ok": False, "error": "look at it", "needsHuman": True})); sys.exit()
did = {"what": "letter", "to": "anna@example.com", "content": {"text": "hello", "token": "sk-abcdefghijklmnopqrstuvwxyz0123456789"}}
did = {"none": [], "two": [did, {**did, "to": "ben@example.com", "content": "x" * 50}], "odd": {"what": 5}}.get(does, did)
print(json.dumps({"ok": True, "output": {"emit": [], "n": n}, **({"did": did} if sys.argv[1] == "send" else {})}))
