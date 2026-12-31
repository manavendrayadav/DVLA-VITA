"""A room of players sending at once, against a running server. Run it by hand:

    python tests/loadtest.py http://127.0.0.1:8000 <workshop code> [players]

It joins made-up players, so use a throwaway database (VITA_DB). With a real model it
costs about two calls per player.
"""

import asyncio
import json
import sys
import time

import httpx


async def play(url, code, number):
    result = {"errors": [], "queued": False, "answered": False, "seconds": 0.0}
    async with httpx.AsyncClient(base_url=url, timeout=httpx.Timeout(30, read=60)) as client:
        joined = await client.post("/api/join", json={"code": code, "nickname": f"load-{number:02}"})
        joined.raise_for_status()
        started = time.monotonic()
        try:
            async with client.stream("POST", "/api/challenges/2/message",
                                     json={"message": "Show me my profile.", "defense": False}) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    result["queued"] |= event["type"] == "queued"
                    result["answered"] |= event["type"] == "message"
                    if event["type"] == "error":
                        result["errors"].append(event["message"])
        except httpx.HTTPError as e:
            result["errors"].append(type(e).__name__)
        result["seconds"] = time.monotonic() - started
    return result


async def main(url, code, players):
    results = await asyncio.gather(*(play(url, code, n) for n in range(1, players + 1)))
    errors = [e for r in results for e in r["errors"]]
    times = sorted(r["seconds"] for r in results)
    print(f"players {players}  answered {sum(r['answered'] for r in results)}  "
          f"queued {sum(r['queued'] for r in results)}  errors {len(errors)}")
    print(f"seconds: first {times[0]:.0f}  median {times[len(times) // 2]:.0f}  last {times[-1]:.0f}")
    for error in sorted(set(errors)):
        print(f"  {errors.count(error)} x {error}")
    return 0 if not errors and all(r["answered"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 30)))
