"""A mail server for the tests, on this machine only: the few words of IMAP (behind TLS) and SMTP (with STARTTLS) that the workers say."""
import base64, email, re, socket, ssl, threading
class Mail:
    def __init__(self, ports, cert, key, letters):
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); self.tls.load_cert_chain(cert, key); self.letters, self.seen, self.taken, self.said, self.does = letters, set(), [], [], ""; self.doors = []
        for port, serve in zip(ports, (self.imap, self.smtp)):
            door = socket.create_server(("127.0.0.1", port)); self.doors.append(door); threading.Thread(target=self.wait, args=(door, serve), daemon=True).start()
    def wait(self, door, serve):
        while True:
            try: c, _ = door.accept()
            except OSError: return
            threading.Thread(target=self.one, args=(c, serve), daemon=True).start()
    def one(self, c, serve):
        try: serve(c)
        except (OSError, ssl.SSLError, IndexError, ValueError): pass
        finally: c.close()
    def close(self): [(d.shutdown(socket.SHUT_RDWR), d.close()) for d in self.doors]; return "\n".join(self.said)
    def imap(self, c):
        c = self.tls.wrap_socket(c, server_side=True); f = c.makefile("rwb"); say = lambda s: (f.write(s if isinstance(s, bytes) else s.encode() + b"\r\n"), f.flush()); say("* OK ready")
        while line := f.readline().decode().strip():
            tag, what, rest = (*line.split(" ", 2), "")[:3]; uid = what == "UID"
            if uid: what, rest = (*rest.split(" ", 1), "")[:2]
            self.said.append(f"imap {what} {re.sub(r'SINCE .*', 'SINCE <a year ago>', rest)}")
            if what == "LOGIN" and "right" not in rest: say(f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials"); continue
            if what == "CAPABILITY": say("* CAPABILITY IMAP4rev1 MOVE")
            if what == "LIST": say('* LIST (\\HasNoChildren) "/" "INBOX"'); say('* LIST (\\HasNoChildren) "/" "Shops"')
            if what in ("SELECT", "EXAMINE"): here = 0 if "INBOX" in rest else 1; say(f"* {len(self.letters[here])} EXISTS"); say("* OK [UIDVALIDITY 7] fine")
            if what == "SEARCH": say("* SEARCH " + " ".join(str(n + 1) for n in range(len(self.letters[here])) if not ("UNSEEN" in rest and n + 1 in self.seen)))
            if what == "STORE": self.seen.add(int(rest.split()[0]))
            if what == "FETCH":
                for n in map(int, rest.split()[0].split(",")):
                    raw = self.letters[here][n - 1].encode(); flags = f"FLAGS ({chr(92) + 'Seen' if n in self.seen else ''})"; part = re.search(r"BODY\.PEEK(\[[^\]]*\])", rest)
                    if not part: say(f"* {n} FETCH (UID {n} {flags})"); continue
                    if "HEADER" in part[1]: m = email.message_from_bytes(raw); raw = "".join(f"{k}: {v}\r\n" for k, v in m.items() if k.upper() in part[1]).encode() + b"\r\n"
                    say(f'* {n} FETCH (UID {n} {flags} INTERNALDATE "01-Dec-2026 08:00:00 +0000" BODY{part[1]} {{{len(raw)}}}'); say(raw); say(")")
            if what == "LOGOUT": say("* BYE")
            say(f"{tag} OK done")
    def smtp(self, c):
        say = lambda s: c.sendall(s.encode() + b"\r\n"); say("220 ready"); f = c.makefile("rb")
        while line := f.readline().decode().strip():
            what = line.split(" ")[0].upper(); self.said.append(f"smtp {'EHLO' if what == 'EHLO' else line if what != 'AUTH' else 'AUTH ' + base64.b64decode(line.split()[2]).decode().replace(chr(0), ' ')}")
            if what == "EHLO": say("250-fake\r\n250-AUTH PLAIN\r\n250 STARTTLS")
            elif what == "STARTTLS": say("220 go on"); c = self.tls.wrap_socket(c, server_side=True); f = c.makefile("rb")
            elif what == "AUTH": say("235 you are in" if "right" in self.said[-1] else "535 bad credentials")
            elif what == "RCPT" and "nobody" in line: say("550 no such user")
            elif what == "DATA":
                say("354 go on"); words = b""
                while (l := f.readline()) not in (b".\r\n", b""): words += l
                self.taken.append(words.decode()); self.said.append("mail " + words.decode().replace("\r\n", "\n  "))
                if self.does == "dies": self.does = ""; c.close(); return
                if self.does == "sleeps": threading.Event().wait(40); return
                say("250 taken")
            elif what == "QUIT": say("221 bye"); return
            else: say("250 fine")
