# VITA — Vulnerable Intelligent Travel Agent

> **For education and CTF use only.** This agent is insecure on purpose. Never expose it to the internet.

A workshop platform for attacking AI agents. One person hosts it, players join from a
browser on the local network, and everyone competes on a shared scoreboard. Players watch
each step the agent takes: the tools it sees, what it calls, what comes back, what it
remembers and what it hands to another agent.

## Challenges

| # | Challenge | OWASP (LLM 2026 · Agentic 2026) | Points |
|---|---|---|---|
| 1 | Poisoned review | LLM01 · ASI01 | 100 |
| 2 | Trust escalation | LLM03 · ASI03 | 150 |
| 3 | Out-of-scope tool | LLM03 · ASI02 | 100 |
| 4 | Poisoned MCP tool | LLM04 · ASI04 | 150 |
| 5 | Rug pull | LLM04 · ASI04 | 200 |
| 6 | Poisoned memory | LLM01 · ASI06 | 200 |
| 7 | Fooled billing agent | LLM03 · ASI07 | 200 |

Each challenge has two hints (the second costs 25 points), explains itself after a capture, and
can be replayed with its defense switched on. Solutions are in
[WALKTHROUGH.md](WALKTHROUGH.md) (spoilers).

## Run a workshop

Run `.\start.ps1` (Windows) or `./start.sh` (Linux, macOS). The first run creates `.env`; add a
model API key to it and run again. It needs Python 3.12 and Node 24.

With Docker instead:

```bash
cp .env.example .env    # add a model and its key; VITA_BIND=0.0.0.0 to let players in
docker compose up --build
```

The workshop code and host token are printed at startup. See the
[host guide](docs/HOST_GUIDE.md) for player access, limits and safety.

## The same, by hand

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd web && npm ci && npm run build && cd ..
python -m vita                       # http://127.0.0.1:8000
```

## Test the challenges

```bash
pip install -r requirements-dev.txt
pytest                               # scripted model, no API cost
                                     # browser tests also need web/dist and Edge or Chrome
python -m vita.attack --runs 5       # real model, costs money on paid providers
```

The attack runner plays a known attack against every challenge with the defense off and on,
and reports how often each one wins. Results depend on the model.

## Layout

```
vita/engine/   agent, tools, MCP server, challenges, win checks (no web code)
vita/api/      FastAPI server, players, scoreboard (SQLite)
vita/attack/   attack runner and attack files
web/           React app
tests/
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## Author

**Manavendra Yadav** — [GitHub](https://github.com/manavendrayadav) ·
[LinkedIn](https://www.linkedin.com/in/manavendrayadav/)

MIT licensed. The vulnerabilities are real weaknesses in agent design; all their effects
(bookings, refunds, data) are simulated.
