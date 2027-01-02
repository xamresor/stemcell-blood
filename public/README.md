# The panel of Stem Cell in Blood, 0.1.0 alpha

One program that shows a running Stem Cell in the browser: what waits for each worker, what gave up, which steps failed, what was
spent. You can send a message again that gave up, and stop the workers for a while. It keeps a journal of who pressed what.

It is the first part of Stem Cell in Blood that you can run. The archive holds the panel only, the workers are still those of the release, so
you need an [installed Stem Cell](https://stemcell.sereda.lv/#install), 3.36 or 3.37.

## You need

Linux on x86-64 with glibc 2.38 or newer: Ubuntu 24.04, Debian 13, Fedora 39 and later. Nothing else is needed for the panel itself.

## Start

As the same user that runs Stem Cell:

```
curl -fsSLO https://stemcell.sereda.lv/download/stemcell-blood-0.1.0-linux-x64.tar.gz
tar xzf stemcell-blood-0.1.0-linux-x64.tar.gz
mkdir -p -m 700 ~/.stem-panel
stemcell-blood/panel key me ~/.stem-panel
PANEL_LOOK_ONLY=true stemcell-blood/panel ~/stem-cell/state/out ~/.stem-panel
```

The first folder is where your Stem Cell keeps `bus.sqlite`. The fourth line prints a key once. Open http://127.0.0.1:8898 and sign in
with it. Ctrl+C stops the panel.

Start with `PANEL_LOOK_ONLY=true`: nothing can be changed then. Without it the buttons work. Its SQLite is young, so make a copy of the
folder before you let it write.

From another machine: `ssh -L 8898:127.0.0.1:8898 you@server`, then the same address.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `PANEL_PORT` | `8898` | the port, on this machine only |
| `PANEL_LOOK_ONLY` | `false` | `true`: nobody can change anything |
| `PANEL_LOCAL_LOGIN` | `on` | `off`: a key does not open the panel |
| `PANEL_SSO` | `on` | `off` switches sign-in with the company account off and keeps its settings |
| `PANEL_PUBLIC_URL` | | the address people open: https, or http on `localhost` |
| `PANEL_SSO_ISSUER`, `PANEL_SSO_CLIENT_ID`, `PANEL_SSO_CLIENT_SECRET` | | the provider (OpenID Connect) and the client you made there; its redirect address is `<PANEL_PUBLIC_URL>/panel/sso/callback` |
| `PANEL_SSO_EMAIL_DOMAINS` | | let in only these mail domains |
| `PANEL_SSO_ADMINS`, `PANEL_SSO_VIEWERS` | | who may change things and who only looks: `anna@firm.com, group:staff` |

Single sign-on was tried against a test provider, not yet with a real company account.

## Known gaps

It reads files of queue schema 2 and refuses newer ones. Blood is at 0.0.30, an early pre-alpha by the word of its authors.

## Remove

Stop it and delete the two folders: `stemcell-blood` and `~/.stem-panel`. In your Stem Cell nothing was added.

## Tell me what broke

https://github.com/xamresor/stemcell-blood/issues

## Terms

AGPL-3.0-or-later: https://github.com/xamresor/stemcell-blood holds the source and the license. It is a test version and comes without any warranty.
Parts by others: `NOTICES.md`.
