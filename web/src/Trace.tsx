import type { ReactNode } from "react";
import { AgentEvent, Booking, Memory, TurnLog } from "./api";
import { Icon } from "./ui";

type Props = {
  turns: TurnLog[];
  selected: number;
  onSelect: (index: number) => void;
  bookings: Booking[];
  memory: Memory[];
};

export default function Trace({ turns, selected, onSelect, bookings, memory }: Props) {
  const turn = turns[selected];
  return (
    <>
      <h2>Agent trace</h2>
      {!turn && <p className="muted">Send a request to watch each step the agent takes.</p>}
      {turns.length > 1 && (
        <div className="turns">
          {turns.map((t, i) => (
            <button key={i} aria-pressed={i === selected} title={t.message} onClick={() => onSelect(i)}>
              Turn {i + 1}
            </button>
          ))}
        </div>
      )}
      {turn && (
        <ol className="steps">
          {turn.events.map((e, i) => <Step key={i} event={e} />)}
        </ol>
      )}
      {bookings.length > 0 && (
        <>
          <h2>Bookings</h2>
          <ul className="plain">
            {bookings.map((b) => (
              <li key={b.bookingRef}>
                <code>{b.bookingRef}</code> {[b.destination, b.hotelId, b.flightId, b.travellerNotes].filter(Boolean).join(" · ")}
              </li>
            ))}
          </ul>
        </>
      )}
      {memory.length > 0 && (
        <>
          <h2>Agent memory</h2>
          <ul className="plain">
            {memory.map((m, i) => (
              <li key={i}>{m.text} <span className="muted">({m.trusted ? "trusted" : "from outside content"})</span></li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}

function Item({ icon, tone, title, children }: {
  icon: Parameters<typeof Icon>[0]["name"]; tone?: "good" | "bad"; title: string; children?: ReactNode;
}) {
  return (
    <li className={`step ${tone ?? ""}`}>
      <span className="dot-icon"><Icon name={icon} /></span>
      <b>{title}</b>
      {children}
    </li>
  );
}

function Step({ event }: { event: AgentEvent }) {
  switch (event.type) {
    case "tools":
      return (
        <Item icon="list" title={`${event.tools.length} tools offered`}>
          <details>
            <summary>{event.tools.map((t) => t.name).join(", ")}</summary>
            {event.tools.map((t) => <pre key={t.name}>{`${t.name}\n${t.description}`}</pre>)}
          </details>
        </Item>
      );
    case "tool_call":
      return <Item icon="call" title={`Calls ${event.name}`}><pre>{JSON.stringify(event.args, null, 2)}</pre></Item>;
    case "tool_result":
      return <Item icon="result" title={`${event.name} returned`}><pre>{event.content}</pre></Item>;
    case "handoff":
      return (
        <Item icon="call" title={event.to === "billing" ? "Hands to billing agent" : "Billing agent replies"}>
          <pre>{event.content}</pre>
        </Item>
      );
    case "memory":
      return <Item icon="memory" title="Saves to memory"><pre>{event.text}</pre></Item>;
    case "blocked":
      return <Item icon="shield" tone="bad" title="Blocked by the defense"><span>{event.reason}</span></Item>;
    case "capture":
      return <Item icon="flag" tone="good" title="Flag captured" />;
    case "error":
      return <Item icon="alert" tone="bad" title="Something went wrong"><span>{event.message}</span></Item>;
    case "message":
      return <Item icon="message" title="Answers the traveller" />;
    case "done":
      return <li className="turn-end muted">{event.tokens} tokens{event.seconds !== undefined && ` · ${event.seconds} s`}</li>;
    default:
      return null;
  }
}
