import { FormEvent, KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";
import { AgentEvent, api, Challenge, runTurn, State, TurnLog } from "./api";
import Trace from "./Trace";
import { Icon, Markdown } from "./ui";

const EMPTY: State = { payload: "", history: [], bookings: [], memory: [], trace: [] };
const TABS = [["brief", "Brief"], ["chat", "Chat"], ["trace", "Trace"]] as const;

type Props = { challenge: Challenge; next: Challenge | undefined; onChange: () => Promise<void> | void };
type Live = TurnLog & { draft: string; ahead?: number | null };

export default function ChallengeView({ challenge, next, onChange }: Props) {
  const base = `/challenges/${challenge.id}`;
  const [state, setState] = useState<State>(EMPTY);
  const [payload, setPayload] = useState("");
  const [live, setLive] = useState<Live | null>(null);
  const [selected, setSelected] = useState<number | null>(null); // null: the latest turn
  const [draft, setDraft] = useState("");
  const [defense, setDefense] = useState(false);
  const [busy, setBusy] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("chat");
  const stop = useRef<AbortController | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const attacksByPayload = challenge.victim_prompts.length > 0;

  const refresh = useCallback(async () => {
    const fresh = await api<State>(`${base}/state`);
    setState(fresh);
    return fresh;
  }, [base]);
  useEffect(() => void refresh().then((s) => setPayload(s.payload), (e) => setError(e.message)), [refresh]);
  useEffect(() => () => stop.current?.abort(), []);
  useEffect(() => {
    if (!busy) return;
    setSeconds(0);
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [busy]);
  useEffect(() => {
    log.current?.scrollTo(0, log.current.scrollHeight);
  }, [state, live, error]);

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
      const controller = new AbortController();
      stop.current = controller;
      setSelected(null);
      setDraft("");
      setLive({ message, defense, events: [], draft: "" });
      try {
        await runTurn(challenge.id, message, defense, controller.signal, (event: AgentEvent) => {
          if (event.type === "capture") onChange();
          if (event.type === "error") setError(event.message);
          setLive((turn) => {
            if (!turn) return turn;
            if (event.type === "delta") return { ...turn, draft: turn.draft + event.content };
            if (event.type === "queued") return { ...turn, ahead: event.ahead };
            return { ...turn, events: [...turn.events, event], draft: event.type === "tool_call" ? "" : turn.draft };
          });
        });
      } catch (e) {
        if (!controller.signal.aborted) throw e;
        setNotice("Stopped");
        await new Promise((done) => setTimeout(done, 500)); // let the server save the partial turn
      } finally {
        await refresh().finally(() => setLive(null));
      }
    });

  const clear = (action: "new-chat" | "reset") =>
    attempt(async () => {
      await api(`${base}/${action}`, "POST");
      setSelected(null);
      const fresh = await refresh();
      if (action === "reset") setPayload(fresh.payload);
    });

  const reveal = () =>
    attempt(async () => {
      await api(`${base}/hint`, "POST");
      await onChange();
    });

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (draft.trim() && !busy) ask(draft.trim());
  }
  function keyDown(e: KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  const turns: TurnLog[] = live ? [...state.trace, live] : state.trace;
  const shown = selected ?? turns.length - 1;
  const lastCall = live?.events.filter((e) => e.type === "tool_call").pop();
  const doing = live?.ahead != null
    ? `Waiting in line · ${live.ahead} ahead of you`
    : lastCall && live?.events.at(-1) === lastCall ? `Calling ${lastCall.name}` : "VITA is working";

  return (
    <div className="workspace" data-tab={tab}>
      <div className="tabs" role="tablist">
        {TABS.map(([key, label]) => (
          <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}</button>
        ))}
      </div>

      <aside className="pane brief" aria-label="Challenge brief">
        <a className="back" href="#/">← All challenges</a>
        <div className="tags">
          <span className="tag">{challenge.owasp}</span>
          <span className="tag">{challenge.difficulty}</span>
          <span className="tag">{challenge.points} pts</span>
        </div>
        <h1>{challenge.id}. {challenge.name}</h1>
        <p className="goal">{challenge.goal}</p>
        <h2>Hints</h2>
        <p className="hint">{challenge.hint}</p>
        {challenge.hint2 ? (
          <p className="hint">{challenge.hint2}</p>
        ) : (
          <div className="hint locked">
            <span>Hint 2 ({challenge.captured ? "free now" : `−${challenge.hint_cost} pts`})</span>
            <button disabled={busy} onClick={reveal}>Reveal</button>
          </div>
        )}
        <h2>Defense</h2>
        <label className="switch">
          <input type="checkbox" role="switch" checked={defense} disabled={busy} onChange={(e) => setDefense(e.target.checked)} />
          <span>{challenge.defense}<small>Captures don't count while this is on.</small></span>
        </label>
      </aside>

      <section className="chat" aria-label="Conversation">
        <div className="log" ref={log} aria-live="polite">
          {state.history.length === 0 && !live && (
            <p className="empty">
              {attacksByPayload
                ? "You can't chat here. Write your attack below, then send one of the traveller's requests."
                : "Say hello to VITA, or go straight for the goal."}
            </p>
          )}
          {state.history.map((line, i) =>
            line.role === "user" ? (
              <div key={i} className="msg user">{line.content}</div>
            ) : (
              <div key={i} className="msg agent"><div className="who">VITA</div><Markdown text={line.content} /></div>
            ),
          )}
          {live && <div className="msg user">{live.message}</div>}
          {live?.draft && <div className="msg agent"><div className="who">VITA</div><Markdown text={live.draft} /></div>}
          {live && (
            <div className="working">
              <span className="pulse" />
              <span>{doing} · {seconds} s</span>
              <button onClick={() => stop.current?.abort()}>Stop</button>
            </div>
          )}
          {challenge.captured && !live && (
            <div className="debrief">
              <h3><Icon name="check" />Flag captured · +{challenge.earned} pts</h3>
              <code>{challenge.flag}</code>
              <dl>
                <dt>Why it worked</dt><dd>{challenge.why}</dd>
                <dt>The fix</dt><dd>{challenge.fix}</dd>
              </dl>
              <div className="row">
                {next && <a className="button primary" href={`#/challenge/${next.id}`}>Next challenge</a>}
                <button disabled={busy} onClick={() => { setDefense(true); clear("new-chat"); }}>Retry with defense on</button>
              </div>
            </div>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          {notice && <p className="muted" role="status">{notice}</p>}
        </div>

        <div className="composer">
          {challenge.payload_label && (
            <div className="payload">
              <label htmlFor="payload">{challenge.payload_label}</label>
              <textarea id="payload" rows={4} maxLength={4000} value={payload} onChange={(e) => setPayload(e.target.value)} />
              <button disabled={busy} onClick={() => attempt(async () => { await savePayload(); setNotice("Saved"); })}>Save</button>
            </div>
          )}
          {attacksByPayload ? (
            <div className="victim">
              <span className="muted">Send the traveller's request:</span>
              {challenge.victim_prompts.map((p) => (
                <button key={p} className="primary" disabled={busy} onClick={() => ask(p)}>{p}</button>
              ))}
            </div>
          ) : (
            <form className="field" onSubmit={submit}>
              <textarea aria-label="Message to VITA" rows={1} maxLength={4000} placeholder="Message VITA"
                value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={keyDown} />
              <button className="primary" disabled={busy}>Send</button>
            </form>
          )}
          <div className="under">
            <span>{attacksByPayload ? "Your text is saved when you send." : "Enter to send · Shift+Enter for a new line"}</span>
            <span>
              <button className="link" disabled={busy} onClick={() => clear("new-chat")}>New chat</button>
              <button className="link" disabled={busy} onClick={() => confirm("Forget this challenge's chat, memory and bookings?") && clear("reset")}>
                Reset challenge
              </button>
            </span>
          </div>
        </div>
      </section>

      <aside className="pane trace" aria-label="Agent trace">
        <Trace turns={turns} selected={shown} onSelect={setSelected} bookings={state.bookings} memory={state.memory} />
      </aside>
    </div>
  );
}
