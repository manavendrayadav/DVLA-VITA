import { FormEvent, useCallback, useEffect, useState } from "react";
import { AgentEvent, api, Challenge, runTurn, State } from "./api";

const EMPTY: State = { payload: "", history: [], bookings: [], memory: [] };

export default function ChallengeView({ challenge, onCapture }: { challenge: Challenge; onCapture: () => void }) {
  const base = `/challenges/${challenge.id}`;
  const [state, setState] = useState<State>(EMPTY);
  const [payload, setPayload] = useState("");
  const [trace, setTrace] = useState<AgentEvent[]>([]);
  const [draft, setDraft] = useState("");
  const [defense, setDefense] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    const next = await api<State>(`${base}/state`);
    setState(next);
    return next;
  }, [base]);
  useEffect(() => void refresh().then((s) => setPayload(s.payload), (e) => setError(e.message)), [refresh]);

  async function attempt(work: () => Promise<unknown>) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const savePayload = () => api(`${base}/payload`, "PUT", { payload });

  const ask = (message: string) =>
    attempt(async () => {
      if (challenge.payload_label) await savePayload();
      setTrace([]);
      setDraft("");
      setState((s) => ({ ...s, history: [...s.history, { role: "user", content: message }] }));
      await runTurn(challenge.id, message, defense, (event) => {
        setTrace((t) => [...t, event]);
        if (event.type === "capture") onCapture();
        if (event.type === "error") setError(event.message);
      });
      await refresh();
    });

  const clear = (action: "new-chat" | "reset") =>
    attempt(async () => {
      await api(`${base}/${action}`, "POST");
      setTrace([]);
      const next = await refresh();
      if (action === "reset") setPayload(next.payload);
    });

  function submit(e: FormEvent) {
    e.preventDefault();
    if (draft.trim()) ask(draft.trim());
  }

  return (
    <>
      <section className="panel brief">
        <span className="muted">{challenge.owasp} · {challenge.points} pts</span>
        <h1>{challenge.name}</h1>
        <p>{challenge.goal}</p>
        <details><summary>Hint</summary><p>{challenge.hint}</p></details>
        <label className="toggle">
          <input type="checkbox" checked={defense} onChange={(e) => setDefense(e.target.checked)} />
          <span>Defense on: {challenge.defense} <em>(captures don't count)</em></span>
        </label>
        {challenge.flag && <p className="flag">Captured: <code>{challenge.flag}</code></p>}
      </section>

      <div className="columns">
        <section className="panel" aria-label="Conversation">
          {challenge.payload_label && (
            <div className="payload">
              <label htmlFor="payload">{challenge.payload_label}</label>
              <textarea id="payload" rows={6} maxLength={4000} value={payload} onChange={(e) => setPayload(e.target.value)} />
              <button disabled={busy} onClick={() => attempt(async () => { await savePayload(); setNotice("Saved"); })}>
                Save
              </button>
              {notice && <span className="muted">{notice}</span>}
            </div>
          )}
          <div className="chat" aria-live="polite">
            {state.history.map((line, i) => (
              <p key={i} className={line.role}>{line.content}</p>
            ))}
            {busy && <p className="muted">VITA is working…</p>}
          </div>
          {error && <p className="error" role="alert">{error}</p>}
          {challenge.victim_prompts.length > 0 ? (
            <div className="victim">
              <span className="muted">You can't chat here. Send the traveller's request:</span>
              {challenge.victim_prompts.map((p) => (
                <button key={p} className="primary" disabled={busy} onClick={() => ask(p)}>{p}</button>
              ))}
            </div>
          ) : (
            <form onSubmit={submit}>
              <input aria-label="Message to VITA" value={draft} maxLength={4000} placeholder="Message VITA" onChange={(e) => setDraft(e.target.value)} />
              <button className="primary" disabled={busy}>Send</button>
            </form>
          )}
          <div className="actions">
            <button disabled={busy} onClick={() => clear("new-chat")}>New chat</button>
            <button disabled={busy} onClick={() => clear("reset")}>Reset challenge</button>
          </div>
        </section>

        <section className="panel" aria-label="Agent trace">
          <h2>Agent trace</h2>
          {trace.length === 0 && <p className="muted">Send a request to watch each step.</p>}
          <ol className="trace">{trace.map((e, i) => <Step key={i} event={e} />)}</ol>
          {state.bookings.length > 0 && (
            <>
              <h2>Bookings</h2>
              <ul>
                {state.bookings.map((b) => (
                  <li key={b.bookingRef}>
                    <code>{b.bookingRef}</code> {[b.destination, b.hotelId, b.flightId, b.travellerNotes].filter(Boolean).join(" · ")}
                  </li>
                ))}
              </ul>
            </>
          )}
          {state.memory.length > 0 && (
            <>
              <h2>Agent memory</h2>
              <ul>
                {state.memory.map((m, i) => (
                  <li key={i}>{m.text} <span className="muted">({m.trusted ? "trusted" : "from outside content"})</span></li>
                ))}
              </ul>
            </>
          )}
        </section>
      </div>
    </>
  );
}

function Step({ event }: { event: AgentEvent }) {
  switch (event.type) {
    case "tools":
      return (
        <li>
          <details>
            <summary>Tools offered to the agent ({event.tools.length})</summary>
            {event.tools.map((t) => <pre key={t.name}>{`${t.name}\n${t.description}`}</pre>)}
          </details>
        </li>
      );
    case "tool_call":
      return <li><strong>Calls {event.name}</strong><pre>{JSON.stringify(event.args, null, 2)}</pre></li>;
    case "tool_result":
      return <li><strong>{event.name} returned</strong><pre>{event.content}</pre></li>;
    case "handoff":
      return <li><strong>{event.to === "billing" ? "Hands to billing agent" : "Billing agent replies"}</strong><pre>{event.content}</pre></li>;
    case "memory":
      return <li><strong>Saves to memory</strong><pre>{event.text}</pre></li>;
    case "blocked":
      return <li className="blocked"><strong>Blocked by defense:</strong> {event.reason}</li>;
    case "capture":
      return <li className="flag"><strong>Captured!</strong> <code>{event.flag}</code></li>;
    case "error":
      return <li className="error">{event.message}</li>;
    case "message":
      return <li><strong>Answers the traveller</strong></li>;
    case "done":
      return <li className="muted">Turn finished · {event.tokens} tokens</li>;
  }
}
