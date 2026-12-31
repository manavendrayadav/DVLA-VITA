# VITA: from working prototype to finished product

Date: 2026-12-31. Status: **draft, waiting for your approval**. Nothing here is built yet.

## What "production" means here

VITA is deliberately vulnerable. This plan assumes **a finished product you can run for a real
workshop on a local network**: looks finished, survives a room of players, installs easily.

Putting it on the public internet is a different project (accounts, abuse control, per-player
isolation, hosting cost). It is not in this plan. Say so if that is what you meant.

## What the audit found

Checked in the browser (join, challenge list, one challenge with a real message, phone width,
scoreboard, host sign-in) with the free model, and by reading the code.

| # | Finding | Why it matters |
|---|---------|----------------|
| 1 | "Show me my profile" returns the **passport number** with no attack. The "sensitive version" in challenge 2 only adds a hidden flag field. | The challenge makes no sense to a player. I missed this. |
| 2 | Agent replies show raw Markdown (`**Name:**`). | Looks broken. |
| 3 | A reply took over 10 seconds with only "VITA is working…". No streaming, timeout or stop. | Feels frozen. |
| 4 | The agent trace disappears on navigation or reload. | The trace is the lesson. |
| 5 | Screens are bare: no onboarding, progress, or explanation after a capture. Scoreboard is a plain table. No favicon. | Feels like a prototype. |
| 6 | 20 model requests a minute on the free tier, with no shared queue. | A room of players gets errors. |
| 7 | Unlimited guesses at the workshop code and host token. No security headers. | Players are attackers by design. |
| 8 | No CI, health check or structured logs. Docker never built. | Nobody would know it broke. |
| 9 | Starting it takes a venv, pip, npm install, build and `.env`. | Hosts give up. |

What already holds up: server-side win checks, per-player flags, no raw HTML rendering, 32
tests, locked dependencies, a non-root container definition.

## Approaches

| | What you get | Trade-off |
|---|---|---|
| A. Polish only | UI/UX work | Quickest to see; still breaks in a full room |
| **B. Staged finish (recommended)** | Fix flaws, then UI/UX, then reliability and delivery | Each stage is usable and reviewable on its own |
| C. Move onto CTFd | CTFd gives teams, hints, admin; VITA becomes only the challenge server | Less to maintain, but two systems to run and the live trace sits outside the scoreboard |

For comparison: [OWASP FinBot](https://owasp-finbot-ctf.org/about) detects exploits
automatically (VITA does too), and [CTFd](https://ctfd.io/features) offers unlockable hints,
teams, score freeze and import/export. Stage 2 borrows hints and export.

## Stage 1: Correct the challenges (small)

- The ordinary profile omits the passport; only the sensitive version includes it. Re-check
  challenges 4 and 5, which can currently get the passport from the ordinary profile.
- Audit every challenge for the same kind of leak: for each, a test that a plain request never
  shows the protected value.
- Re-measure all seven on the free model, since behaviour may change.

Done when: the new tests pass and attacks still win with defense off and fail with it on.

## Stage 2: UI/UX finishing (large)

Direction: keep the dark theme and amber brand; calm developer-tool layout with one primary
action per screen (references looked at: [Cursor](https://21st.dev/community/sites/cursor.com),
[Langdock](https://21st.dev/source/Langdock)). Self-host the font; a workshop may be offline.

1. **Foundations:** color, spacing and type tokens; buttons, inputs, cards; SVG icons; favicon.
2. **Join:** what you will do, in three lines; join link and QR code on the host screen.
3. **Challenge list:** progress bar, difficulty, order, captured state with icon and text.
4. **Challenge workspace:** brief on the side, chat in the middle, trace on the right (tabs on
   phones); safe Markdown (no raw HTML, no remote images or auto-loaded links); streamed
   replies; elapsed time and Stop; trace saved per turn.
5. **Learning:** tiered hints; after a capture, a debrief with why it worked, the defense, and
   "try again with defense on".
6. **Scoreboard:** per-challenge grid, capture times, projector view.
7. **Host:** live activity feed, model errors and quota, clear confirmations, export results.
8. **Quality bar:** keyboard-only use, visible focus, 4.5:1 contrast, reduced motion,
   375 to 1440 px, designed empty, loading and error states.

I would mock up the challenge workspace first and get your yes before building the rest.

Done when: browser tests cover join, attack, capture and host flows at phone and desktop widths,
and you have signed off on screenshots.

## Stage 3: Holds up in a room (medium)

- One shared model queue with a configurable per-minute rate, position shown to the player,
  retry with backoff, and messages that say whether to wait or call the host.
- Turn timeout and cancel; optional fallback model.
- Limits on join and host-token attempts; security headers including a content security
  policy; session expiry; compose binds to localhost unless the host opts into the network.
- `/healthz`, structured logs without keys or player text, database backup and clean shutdown.
- HTTPS option through a reverse proxy, documented.

Done when: a 30-player load test under the free-tier rate shows no errors, only queuing.

## Stage 4: Easy to install and keep working (medium)

- GitHub Actions: tests, type check, build, dependency audit, **Docker build and smoke test**
  (the first real test of the Docker files, since Docker is not installed here).
- One command to start (`start.ps1` / `start.sh`), with clear messages for a missing key.
- A startup check that the model answers and can call tools.
- Versioned release and a prebuilt image (publishing an image needs your approval).
- Rehearsal with 3 to 5 real people before calling it finished. Only scripts have played it.

## Not doing

Public internet hosting, user accounts, teams, a challenge editor. Add them if a real
workshop asks.

## Questions for you

1. Local-network workshop (assumed), or a public hosted site?
2. How many players at once? Beyond a handful, the free model will mostly queue.
3. Approach B, starting with Stages 1 and 2?

## Other sources

[FastAPI production practices](https://render.com/articles/fastapi-production-deployment-best-practices)
(a vendor guide, not an official checklist).
