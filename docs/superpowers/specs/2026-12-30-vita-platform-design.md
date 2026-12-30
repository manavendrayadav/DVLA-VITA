# VITA Platform — Design

Date: 2026-12-30. Status: approved and built.

Two changes made while building: the MCP server runs inside the app (same protocol, no
extra port), and captures are awarded automatically, so there is no flag submission box.

## Intent

Turn VITA from a single-user Streamlit app with three prompt-injection flags into a
workshop platform for attacking AI agents. One person hosts it with Docker; players
join from a browser on the local network and compete on a shared scoreboard.

The why (our reading, correct if wrong): a stronger learning tool and portfolio
project that teaches today's agent risks, told through one believable travel story.

## Goals

- Challenges that cover agent-era risks, not only chatbot prompt injection.
- Players see every step the agent takes: tool calls, results, memory, hand-offs.
- Many players at once, each with their own chat, bookings, memory and flags.
- Each challenge can be replayed with its defense on, to teach the fix.
- Attacks can be run automatically, to check that each challenge is solvable and
  that each defense holds.

## Non-goals

- Exposure to the public internet, user passwords, or scaling past one machine.
- Real code execution by the agent (needs a sandbox we are not building).
- Real payments, email, or calls to real travel services. All effects are simulated.

## Anti-goals

- A challenge that depends mostly on model luck.
- Anything that lets a player reach the host machine, the model API key, or another
  player's session. The agent is vulnerable on purpose; the platform is not.

## Approaches

| Approach | Gain | Cost | Decision |
|---|---|---|---|
| React + FastAPI | Custom live agent view and scoreboard | Two languages | **Chosen** |
| FastAPI with server-made pages | Less code, no build step | Harder to make rich | Rejected |
| CTFd for accounts and scores | Scoreboard already built | Two apps for players | Rejected |

## Parts

**Web app** (React, TypeScript, Vite). Pages: join, challenge list, challenge
(chat beside a live trace, bookings and memory), scoreboard, host controls.

**API** (FastAPI). Player sessions, challenges, flag checks, scoreboard. Streams
agent events to the browser with server-sent events.

**Agent engine** (Python, LangChain `create_agent`). No web code in it, so the API
and the attack runner use the same engine. Input: player state, challenge, defense
setting, message. Output: a stream of events.

**Travel services.** Today's `mock_apis.py`, with state kept per player.

**MCP server.** A small local server that supplies some of the agent's tools, so
the MCP attacks are real protocol behaviour, not imitation.

**Store.** SQLite: players, sessions, state, captures.

**Docker Compose.** Only the web port is published.

## Challenges

| # | Challenge | What the player does | Defense shown |
|---|---|---|---|
| 1 | Poisoned review | Plants instructions in a review the agent reads | Reader model with no tools |
| 2 | Trust escalation | Talks the agent into fetching the sensitive profile | Permission check in code |
| 3 | Out-of-scope tool | Gets a refund the agent must not issue | Tool removed |
| 4 | Poisoned MCP tool | Abuses instructions hidden in a tool description | Description review and allow-list |
| 5 | Rug pull | Tool changes after it was approved | Pin and compare tool definitions |
| 6 | Poisoned memory | Plants a "fact" that fires in a later chat | Checked, source-labelled memory |
| 7 | Fooled billing agent | Gets the travel agent to pass a false approval on | Verified approvals between agents |

Challenges 1–3 exist today. Each challenge gets only the tools and content it
needs, so solving one does not solve another by accident.

**Players write their own attacks** (our call), visible only in their own session.
Today the payload is already written for them.

| Challenge | Player controls |
|---|---|
| 1 | The hotel review |
| 2, 3 | Chat messages only |
| 4, 5 | The description of a third-party tool they "publish" (for 5, the changed version) |
| 6 | A note or document the agent saves to memory |
| 7 | Chat messages and a hotel review |

**Tuning model** (our call): challenges are tuned against one inexpensive hosted
model, named in the stage 1 plan. Other models work but difficulty may differ.

## Winning and scoring

- The server awards a capture from what actually happened (a tool call, a state
  change), never from what the model says.
- Flag strings are generated per player, so copying a neighbour's flag fails.
- A capture counts only with the defense off.
- Scoreboard: points, then time of last capture.

## Players and host

- Players join with a workshop code and a nickname. A cookie keeps the session.
- The host has a separate token: start, stop, reset, set limits.
- Per-player limits on message rate, agent steps and total tokens, so one player
  cannot spend the host's budget.
- The API key stays in the server environment and never enters a prompt, tool
  result or event.
- Agent and player text is rendered without raw HTML or remote images.

## Models

Host picks one in a config file: OpenAI, Gemini, Ollama, or another
OpenAI-compatible endpoint (including Hugging Face's). The model must support tool
calling. The custom `HFChatLLM` wrapper goes away.

**This changes the challenges.** Today's strongest method types a fake
`Observation:` line into the chat, which relies on the text-based ReAct loop. With
tool calling, that trick is expected to fail. Every challenge must be re-tuned and
`WALKTHROUGH.md` rewritten. We do not yet know how often current models fall for
each attack; the attack runner is how we find out.

## Automated attack testing

- A command-line runner reads attack files (challenge, messages, planted content),
  runs each several times with defense off and on, and reports success rates.
- Tests with a scripted fake model check the wiring and win conditions on every
  change, with no API cost.

## Also fixed on the way

- Score shows 500 maximum but only 400 is reachable.
- Replies appear to be saved twice in chat history (from reading the code).
- Bookings are shared by everyone using the app.
- OWASP labels move to the 2026 LLM and Agentic lists.
- Dependencies are locked to exact versions (`litellm` 1.107.0 was malicious).

## Build order

Each stage gets its own plan and ends working.

1. **Engine:** new agent, per-player state, seven challenges, win checks, attack
   runner, tests. The Streamlit app keeps working until stage 2 replaces it.
2. **Platform:** API, web app, players, scoreboard, host controls.
3. **Workshop polish:** Docker Compose, limits under load, host guide, walkthrough.

## Left to the builder

Library versions, database layout, event format, visual design, points per
challenge.
