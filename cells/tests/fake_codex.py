#!/usr/bin/env python3
"""Codex for the tests: it says what it was asked and what it can see, as the events and the file that the real one leaves. It reaches nobody."""
import json, os, pathlib, sys
if sys.argv[1:] == ["login", "status"]: print(os.environ.get("FAKE_LOGIN", "Logged in using ChatGPT")); sys.exit()
at = pathlib.Path(sys.argv[sys.argv.index("-o") + 1]); question = sys.stdin.read(); does = next((w[3:] for w in question.split() if w.startswith("do:")), "answer"); home = pathlib.Path(os.environ["HOME"])
args = [a if "stem-cell-codex-" not in a else "<scratch>/last.txt" for a in sys.argv[1:]]
sees = {"home": sorted(x.name for x in home.iterdir()) if home.exists() else None, "elsewhere": os.path.exists("/etc/passwd"), "secret": (home / "secret.txt").exists(), "cwd": os.path.basename(os.getcwd())}
say = lambda **e: print(json.dumps(e))
if does == "nothing": sys.stderr.write("usage limit reached"); sys.exit(1)
if does == "mute": sys.stderr.write("it broke"); sys.exit(2)
say(type="thread.started")
if does == "error": say(type="error", message="stream disconnected before completion"); sys.exit(1)
if does == "failed": say(type="turn.failed", error={"message": "no such thing"}); sys.exit(0)
if does == "code": sys.stderr.write("it ended badly"); sys.exit(5)
say(type="item.completed", item={"type": "agent_message", "text": "first"}); text = json.dumps({"args": args, "sees": sees})
if does == "events": say(type="item.completed", item={"type": "agent_message", "text": "only in the events"})
elif does != "empty": at.write_text(text)
else: at.write_text("  ")
if does != "uncounted": say(type="turn.completed", usage={"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50})
