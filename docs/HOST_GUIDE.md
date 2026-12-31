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
4. Start: `docker compose up --build`. Without Docker, set `VITA_HOST=0.0.0.0` in `.env` so other
   computers can connect, then run `python -m vita`.

## OpenRouter

OpenRouter works through the OpenAI settings shown in `.env.example`, and the free model
there costs nothing. Free models are limited to 20 requests a minute and, on the account
used for testing, 1000 a day, shared by all players. That suits a small group; a room of
players will hit the per-minute limit and see errors. Free providers may also log what is
sent, so tell players not to type anything personal.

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

## Safety

- Traffic is plain HTTP. Use a network you trust, and do not forward the port to the internet.
- The agent is vulnerable on purpose. The server is meant not to be: it has no tool that
  touches the host, and the model key never enters a prompt. Do not add such tools.
- Stop the server after the workshop.
