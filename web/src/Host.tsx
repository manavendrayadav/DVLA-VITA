import QRCode from "qrcode";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, Score } from "./api";
import { ScoreTable } from "./App";

type Limits = { per_minute: number; max_steps: number; token_budget: number };
type Activity = { at: number; nickname: string; challenge: number; kind: "capture" | "hint" | "blocked" | "error" };
type Status = {
  running: boolean; join_code: string; join_url: string | null; limits: Limits;
  players: { nickname: string; tokens_used: number }[]; scoreboard: Score[]; activity: Activity[];
};

const SAID = { capture: "captured a flag on", hint: "opened a hint on", blocked: "was blocked by the defense on", error: "hit an error on" };
const LOCAL = ["localhost", "127.0.0.1", "[::1]"];

export default function Host({ board }: { board: boolean }) {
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
      <main className="center">
        <form className="join panel" onSubmit={(e) => { e.preventDefault(); setToken(String(new FormData(e.currentTarget).get("token"))); }}>
          <h1>Host controls</h1>
          <label>Host token<input name="token" type="password" required /></label>
          <button className="primary">Open</button>
          <p className="muted">The token is printed in the terminal that started VITA.</p>
          {error && <p className="error" role="alert">{error}</p>}
        </form>
      </main>
    );
  }

  if (board) {
    return (
      <main className="page big">
        <h1><span className="brand">VITA</span> scoreboard · code {status.join_code}</h1>
        <ScoreTable rows={status.scoreboard} />
        <p><a href="#/host">Back to host controls</a></p>
      </main>
    );
  }

  const base = status.join_url ?? (LOCAL.includes(location.hostname) ? null : location.origin);
  const tokens = status.players.reduce((sum, p) => sum + p.tokens_used, 0);
  const errors = status.activity.filter((a) => a.kind === "error").length;

  function saveLimits(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    act("/limits", "PUT", Object.fromEntries([...form].map(([k, v]) => [k, Number(v)])));
  }

  async function download() {
    const data = await call<unknown>("/export");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    link.download = "vita-results.json";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <main className="page">
      <section className="panel host-top">
        <div>
          <h1>Host controls</h1>
          <p>Workshop code</p>
          <p className="code">{status.join_code}</p>
          {base ? (
            <p className="muted">Players open <code>{`${base}/#/join?code=${status.join_code}`}</code></p>
          ) : (
            <p className="muted">
              This address only works on this computer. To get a join link and QR code, start VITA with
              <code> VITA_HOST=0.0.0.0</code> and open this page by your network address, or set <code>VITA_PUBLIC_URL</code>.
            </p>
          )}
          <p className="muted">
            {status.players.length} players · {tokens.toLocaleString()} tokens used · {errors} recent errors · game{" "}
            {status.running ? "running" : "paused"}
          </p>
        </div>
        {base && <JoinQr url={`${base}/#/join?code=${status.join_code}`} />}
      </section>

      <section className="panel">
        <div className="row">
          <button className="primary" onClick={() => act(status.running ? "/stop" : "/start")}>
            {status.running ? "Pause game" : "Resume game"}
          </button>
          <a className="button" href="#/host/board">Projector view</a>
          <button onClick={() => download().catch((e) => setError(e.message))}>Export results</button>
          <button className="danger" onClick={() =>
            confirm(`Delete ${status.players.length} players with their scores and chats? This can't be undone.`) && act("/reset")}>
            Reset workshop
          </button>
        </div>
        <form className="limits" onSubmit={saveLimits}>
          <label>Messages per minute<input name="per_minute" type="number" min={1} max={600} defaultValue={status.limits.per_minute} /></label>
          <label>Agent steps<input name="max_steps" type="number" min={2} max={20} defaultValue={status.limits.max_steps} /></label>
          <label>Tokens per player<input name="token_budget" type="number" min={0} defaultValue={status.limits.token_budget} /></label>
          <button>Save limits</button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
      </section>

      <ScoreTable rows={status.scoreboard} />

      <section className="panel">
        <h3>Live activity</h3>
        {status.activity.length === 0 && <p className="muted">Nothing yet. Captures, hints and errors show up here.</p>}
        <ul className="feed">
          {status.activity.map((a, i) => (
            <li key={i} className={a.kind === "error" ? "error" : ""}>
              <span className="muted">{new Date(a.at * 1000).toLocaleTimeString()}</span>
              <span>{a.nickname} {SAID[a.kind]} challenge {a.challenge}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel table-wrap">
        <h3>Token use</h3>
        <table>
          <thead><tr><th>Player</th><th>Used</th><th>Budget</th></tr></thead>
          <tbody>
            {status.players.map((p) => (
              <tr key={p.nickname}>
                <td>{p.nickname}</td><td>{p.tokens_used.toLocaleString()}</td><td>{status.limits.token_budget.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  );
}

function JoinQr({ url }: { url: string }) {
  const [src, setSrc] = useState("");
  useEffect(() => void QRCode.toDataURL(url, { width: 320, margin: 0 }).then(setSrc), [url]);
  return src ? <img className="qr" src={src} alt="QR code that opens the join page" /> : null;
}
