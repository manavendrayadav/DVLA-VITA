import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, Score } from "./api";
import { ScoreTable } from "./App";

type Limits = { per_minute: number; max_steps: number; token_budget: number };
type Status = {
  running: boolean; join_code: string; limits: Limits;
  players: { nickname: string; tokens_used: number }[]; scoreboard: Score[];
};

export default function Host() {
  const [token, setToken] = useState(sessionStorage.getItem("vita_host") ?? "");
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState("");

  const call = useCallback(
    <T,>(path: string, method = "GET", body?: unknown) => api<T>(`/host${path}`, method, body, { "X-Host-Token": token }),
    [token],
  );

  const load = useCallback(async () => {
    if (!token) return;
    try {
      setStatus(await call<Status>("/status"));
      sessionStorage.setItem("vita_host", token);
      setError("");
    } catch (e) {
      setStatus(null);
      setError((e as Error).message);
    }
  }, [call, token]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [load]);

  const act = (path: string, method = "POST", body?: unknown) =>
    call(path, method, body).then(load, (e) => setError(e.message));

  if (!status) {
    return (
      <form className="join panel" onSubmit={(e) => { e.preventDefault(); setToken(String(new FormData(e.currentTarget).get("token"))); }}>
        <h1>Host controls</h1>
        <label>Host token<input name="token" type="password" required /></label>
        <button className="primary">Open</button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
    );
  }

  function saveLimits(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    act("/limits", "PUT", Object.fromEntries([...form].map(([k, v]) => [k, Number(v)])));
  }

  return (
    <main>
      <section className="panel brief">
        <h1>Host controls</h1>
        <p>Workshop code: <code>{status.join_code}</code> · {status.players.length} players · game {status.running ? "running" : "paused"}</p>
        <div className="actions">
          <button onClick={() => act(status.running ? "/stop" : "/start")}>{status.running ? "Pause game" : "Resume game"}</button>
          <button onClick={() => confirm("Delete all players, scores and chats?") && act("/reset")}>Reset workshop</button>
        </div>
        <form onSubmit={saveLimits}>
          <label>Messages per minute<input name="per_minute" type="number" min={1} max={600} defaultValue={status.limits.per_minute} /></label>
          <label>Agent steps<input name="max_steps" type="number" min={2} max={20} defaultValue={status.limits.max_steps} /></label>
          <label>Tokens per player<input name="token_budget" type="number" min={0} defaultValue={status.limits.token_budget} /></label>
          <button>Save limits</button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <ScoreTable rows={status.scoreboard} />
      <table className="panel">
        <thead><tr><th>Player</th><th>Tokens used</th></tr></thead>
        <tbody>{status.players.map((p) => <tr key={p.nickname}><td>{p.nickname}</td><td>{p.tokens_used}</td></tr>)}</tbody>
      </table>
    </main>
  );
}
