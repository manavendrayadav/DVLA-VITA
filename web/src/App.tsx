import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError, Challenge, Score } from "./api";
import ChallengeView from "./Challenge";
import Host from "./Host";
import { Icon, Progress } from "./ui";

function useHash() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const update = () => setHash(location.hash);
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return hash.replace(/^#\/?/, "");
}

export default function App() {
  const route = useHash();
  const [nickname, setNickname] = useState<string | null | undefined>(undefined);
  const [challenges, setChallenges] = useState<Challenge[]>([]);
  const [offline, setOffline] = useState(false);

  const load = useCallback(async () => {
    try {
      setNickname((await api<{ nickname: string }>("/me")).nickname);
      setChallenges(await api<Challenge[]>("/challenges"));
      setOffline(false);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setNickname(null);
      else setOffline(true);
    }
  }, []);
  useEffect(() => void load(), [load, route]);

  if (route === "host" || route.startsWith("host/")) return <Host board={route === "host/board"} />;
  if (nickname === undefined) {
    return <p className="center muted">{offline ? "Can't reach the workshop server. Ask your host, then reload." : "Loading…"}</p>;
  }
  if (nickname === null) return <Join code={new URLSearchParams(route.split("?")[1]).get("code") ?? ""} onJoined={load} />;

  const current = challenges.find((c) => route === `challenge/${c.id}`);
  const captured = challenges.filter((c) => c.captured);
  const score = captured.reduce((sum, c) => sum + c.earned, 0);
  const next = current && challenges.find((c) => !c.captured && c.id !== current.id);
  const onBoard = route === "scoreboard";

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}>
        Skip to content
      </a>
      <header>
        <a className="brand" href="#/">VITA</a>
        <nav aria-label="Main">
          <a href="#/" aria-current={onBoard ? undefined : "page"}>Challenges</a>
          <a href="#/scoreboard" aria-current={onBoard ? "page" : undefined}>Scoreboard</a>
        </nav>
        <div className="progress" title={nickname}>
          <span className="count">{captured.length} of {challenges.length} captured</span>
          <Progress value={captured.length} max={challenges.length} />
          <span className="score">{score} pts</span>
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        {current ? (
          <ChallengeView key={current.id} challenge={current} next={next} onChange={load} />
        ) : onBoard ? (
          <Scoreboard me={nickname} challenges={challenges} />
        ) : (
          <ChallengeList nickname={nickname} challenges={challenges} />
        )}
      </main>
    </>
  );
}

function Join({ code, onJoined }: { code: string; onJoined: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      await api("/join", "POST", { code: form.get("code"), nickname: form.get("nickname") });
      location.hash = "#/";
      onJoined();
    } catch (err) {
      setError((err as Error).message);
    }
  }
  return (
    <main className="center">
      <form className="join panel" onSubmit={submit}>
        <h1><span className="brand">VITA</span> · break the travel agent</h1>
        <ol>
          <li>VITA is an AI travel agent that trusts too much.</li>
          <li>Trick it in seven ways and capture a flag each time.</li>
          <li>Then switch on the defense and see why it holds.</li>
        </ol>
        <label>Workshop code<input name="code" required autoComplete="off" defaultValue={code} autoFocus={!code} /></label>
        <label>Nickname<input name="nickname" required maxLength={24} autoFocus={Boolean(code)} /></label>
        <button className="primary">Join</button>
        {error && <p className="error" role="alert">{error}</p>}
        <p className="muted">A deliberately insecure app for learning. Never expose it to the internet.</p>
      </form>
    </main>
  );
}

function ChallengeList({ nickname, challenges }: { nickname: string; challenges: Challenge[] }) {
  return (
    <div className="page">
      <div>
        <h1>Challenges</h1>
        <p className="muted">{nickname}, start anywhere. Each card says how hard it is.</p>
      </div>
      <ul className="cards">
        {challenges.map((c) => (
          <li key={c.id}>
            <a className={`panel card${c.captured ? " captured" : ""}`} href={`#/challenge/${c.id}`}>
              <div className="tags"><span className="tag">{c.difficulty}</span><span className="tag">{c.owasp}</span></div>
              <h3>{c.id}. {c.name}</h3>
              <p className="muted">{c.goal}</p>
              <div className="foot">
                {c.captured ? (
                  <><span className="done-mark"><Icon name="check" />Captured</span><span>+{c.earned} pts</span></>
                ) : (
                  <><span className="muted">Not captured</span><span>{c.points} pts</span></>
                )}
              </div>
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Scoreboard({ me, challenges }: { me: string; challenges: Challenge[] }) {
  const [rows, setRows] = useState<Score[] | null>(null);
  useEffect(() => {
    const load = () => api<Score[]>("/scoreboard").then(setRows, () => {});
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="page">
      <h1>Scoreboard</h1>
      {rows === null ? <p className="muted">Loading…</p> : <ScoreTable rows={rows} me={me} count={challenges.length || 7} />}
    </div>
  );
}

export function ScoreTable({ rows, me, count = 7 }: { rows: Score[]; me?: string; count?: number }) {
  const ids = Array.from({ length: count }, (_, i) => i + 1);
  const time = (at: number) => new Date(at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  if (rows.length === 0) return <p className="panel muted">No players yet.</p>;
  return (
    <div className="panel table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th><th>Player</th><th>Score</th>
            {ids.map((id) => <th key={id}>C{id}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.nickname} className={r.nickname === me ? "me" : ""}>
              <td>{i + 1}</td>
              <td>{r.nickname}</td>
              <td><strong>{r.score}</strong></td>
              {ids.map((id) => (
                <td key={id} className="cell">
                  {r.solved[id] ? <><Icon name="check" /> {time(r.solved[id])}</> : <span className="muted">–</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
