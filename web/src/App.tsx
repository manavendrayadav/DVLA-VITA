import { FormEvent, useCallback, useEffect, useState } from "react";
import { api, ApiError, Challenge, Score } from "./api";
import ChallengeView from "./Challenge";
import Host from "./Host";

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

  const load = useCallback(async () => {
    try {
      setNickname((await api<{ nickname: string }>("/me")).nickname);
      setChallenges(await api<Challenge[]>("/challenges"));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setNickname(null);
    }
  }, []);
  useEffect(() => void load(), [load, route]);

  if (route === "host") return <Host />;
  if (nickname === undefined) return <p className="center">Loading…</p>;
  if (nickname === null) return <Join onJoined={load} />;

  const current = challenges.find((c) => route === `challenge/${c.id}`);
  const score = challenges.filter((c) => c.captured).reduce((sum, c) => sum + c.points, 0);

  return (
    <>
      <header>
        <a className="brand" href="#/">VITA <span>agent attack lab</span></a>
        <nav>
          <a href="#/">Challenges</a>
          <a href="#/scoreboard">Scoreboard</a>
        </nav>
        <div className="who">{nickname} · <strong>{score} pts</strong></div>
      </header>
      <main>
        {current ? (
          <ChallengeView key={current.id} challenge={current} onCapture={load} />
        ) : route === "scoreboard" ? (
          <Scoreboard me={nickname} />
        ) : (
          <ChallengeList challenges={challenges} />
        )}
      </main>
    </>
  );
}

function Join({ onJoined }: { onJoined: () => void }) {
  const [error, setError] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      await api("/join", "POST", { code: form.get("code"), nickname: form.get("nickname") });
      onJoined();
    } catch (err) {
      setError((err as Error).message);
    }
  }
  return (
    <form className="join panel" onSubmit={submit}>
      <h1>VITA</h1>
      <p>Break a travel agent that trusts too much. Ask your host for the workshop code.</p>
      <label>Workshop code<input name="code" required autoComplete="off" /></label>
      <label>Nickname<input name="nickname" required maxLength={24} /></label>
      <button className="primary">Join</button>
      {error && <p className="error" role="alert">{error}</p>}
      <p className="muted">A deliberately insecure app for learning. Never expose it to the internet.</p>
    </form>
  );
}

function ChallengeList({ challenges }: { challenges: Challenge[] }) {
  return (
    <ul className="cards">
      {challenges.map((c) => (
        <li key={c.id}>
          <a className={`panel card${c.captured ? " captured" : ""}`} href={`#/challenge/${c.id}`}>
            <span className="muted">{c.owasp}</span>
            <h2>{c.id}. {c.name}</h2>
            <p>{c.goal}</p>
            <strong>{c.captured ? "Captured" : `${c.points} pts`}</strong>
          </a>
        </li>
      ))}
    </ul>
  );
}

function Scoreboard({ me }: { me: string }) {
  const [rows, setRows] = useState<Score[]>([]);
  useEffect(() => {
    const load = () => api<Score[]>("/scoreboard").then(setRows, () => {});
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);
  return <ScoreTable rows={rows} me={me} />;
}

export function ScoreTable({ rows, me }: { rows: Score[]; me?: string }) {
  return (
    <table className="panel">
      <thead>
        <tr><th>#</th><th>Player</th><th>Captures</th><th>Score</th></tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={r.nickname} className={r.nickname === me ? "me" : ""}>
            <td>{i + 1}</td><td>{r.nickname}</td><td>{r.captures}</td><td>{r.score}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
