"""A model for the tests: it takes the next answer from a list, and writes down what it was asked. It reaches nobody."""
import json, pathlib, sys, time
at = pathlib.Path(sys.argv[1]); asked = at.parent / "model.asked"; question = sys.stdin.read(); answers = json.loads(at.read_text())
asked.write_text((asked.read_text() if asked.exists() else "") + json.dumps([sys.argv[2:], question], ensure_ascii=False) + "\n")
a = answers.pop(0) if answers else {"err": "no more answers", "code": 9}; at.write_text(json.dumps(answers, ensure_ascii=False))
sys.stdout.write(a.get("text") or (json.dumps(a["out"], ensure_ascii=False) if "out" in a else "")); sys.stderr.write(a.get("err", "")); sys.exit(a.get("code", 0))
