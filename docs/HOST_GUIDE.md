# Host guide

## Before the workshop

1. Copy `.env.example` to `.env` and add your key. Use a key with a spending limit set at
   your provider. The challenges are tuned on `gemini-3.1-flash-lite`; other models can be
   much harder or easier, so check them with step 3. Also check your provider's rate limits:
   many players share one key.
2. Set `VITA_JOIN_CODE` and `VITA_HOST_TOKEN` in `.env`, or note the random ones printed at
   startup (they change on every restart if left empty).
3. Run `python -m vita.attack --runs 5` to see which challenges your model falls for.
   In Docker: `docker compose run --rm vita python -m vita.attack --runs 5`.
4. Start. By default only your own computer can connect. To let players in, set
   `VITA_BIND=0.0.0.0` (Docker: `docker compose up --build`) or `VITA_HOST=0.0.0.0` (without
   Docker: `python -m vita`) in `.env`.

## OpenRouter

OpenRouter works through the OpenAI settings shown in `.env.example`, and the free model
there costs nothing. Free models are limited to 20 requests a minute and, on the account
used for testing, 1000 a day, shared by all players. VITA queues model calls to stay under
the per-minute limit (18 by default), so a full room waits instead of seeing errors: with 30
players sending at once, the last one waits several minutes. The daily limit is not tracked.
Free providers may also log what is sent, so tell players not to type anything personal.

## Before players arrive

At startup VITA asks the model for one tool call and logs `model check passed` or
`model check failed` with the reason. `VITA_CHECK_MODEL=0` skips it.

## When the model is slow or failing

- Players see their place in line. Time in line does not count against the turn.
- A turn is stopped after `VITA_TURN_TIMEOUT` seconds of model time (120).
- The player is told whether to wait or to call you. The server log names the kind of error and
  its status code, never the key or what a player typed.
- `VITA_FALLBACK_MODEL` names a second model for when the first one fails.

## Model quota

A Google free-tier key allows 500 requests a day per model, shared by all players. One
message usually takes 2 to 4 requests, so that is only about 150 messages. For a workshop,
use a paid key with a spending limit, or a local model.

## Players

Find your computer's LAN address (`ipconfig` on Windows, `ip addr` on Linux). Players open
`http://<that address>:8000` and enter the workshop code and a nickname. You may need to
allow port 8000 through your firewall on private networks only.

The host page shows a join link and QR code with the workshop code filled in, as long as you open
it by your network address. If players reach VITA some other way (Docker with a different host
name, a proxy), set `VITA_PUBLIC_URL` to the address they use.

A player's session is a browser cookie. Clearing it loses access to that nickname.

## Host controls

Open `http://localhost:8000/#/host` and enter the host token. You can pause the game, show the
scoreboard full screen (projector view), follow captures, hints and errors as they happen, export
the results as JSON, reset the workshop (deletes players, scores and chats) and set limits:

| Limit | Default |
|---|---|
| Messages per player per minute | 10 |
| Agent steps per message | 8 |
| Total tokens per player | 200,000 |

The token limit is checked before each message, so a player can overshoot it by one turn.
It counts only what your model provider reports.

## Scoring

Each challenge is worth its listed points. Opening the second hint before capturing takes 25 off
that challenge; opening it afterwards is free. A player who presses **Stop** ends the agent's turn,
and the tokens already used still count.

## Signing in, backups and health

- A player stays signed in for `VITA_SESSION_HOURS` (24). After that the nickname stays taken
  until you reset the workshop.
- Ten wrong codes or host tokens in a minute from one address make that address wait.
- The database is copied to `backups/` beside it at every start and before a reset; the last five
  are kept. To restore one, stop VITA and copy it over `data/vita.db`.
- `GET /healthz` answers `{"ok": true}` while the server can read its database.

## HTTPS

Put a reverse proxy in front and keep VITA on this computer only. With
[Caddy](https://caddyserver.com/), one line does it:

```bash
caddy reverse-proxy --from vita.local --to 127.0.0.1:8000
```

Players' browsers must trust the certificate (`caddy trust` covers only your own machine). Set
`VITA_PUBLIC_URL` to the HTTPS address so the join link uses it.

## Releases

`Actions > Release > Run workflow` on `main`, with a version such as `v2.0.0`, publishes a container
image to GitHub's registry and a GitHub release. Nothing is published any other way. A new image
is private until you change its visibility in the repository's package settings.

## Rehearse first

Automated tests and a load script are not people. Before a real workshop, have three to five
people join from their own devices and play, and watch for where they get stuck.

## Safety

- Without a proxy, traffic is plain HTTP. Use a network you trust, and do not forward the port to the internet.
- The agent is vulnerable on purpose. The server is meant not to be: it has no tool that
  touches the host, and the model key never enters a prompt. Do not add such tools.
- Stop the server after the workshop.
