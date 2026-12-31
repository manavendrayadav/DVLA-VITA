export type Challenge = {
  id: number; name: string; owasp: string; points: number; goal: string; hint: string;
  defense: string; difficulty: string; victim_prompts: string[]; payload_label: string;
  captured: boolean; flag: string | null; earned: number;
  hint2: string | null; hint_cost: number; why: string | null; fix: string | null;
};
export type Booking = { bookingRef: string; hotelId: string; flightId: string; destination: string; travellerNotes: string };
export type Memory = { text: string; chat: number; trusted: boolean };
export type ChatLine = { role: "user" | "assistant"; content: string };
export type TurnLog = { message: string; defense: boolean; events: AgentEvent[] };
export type State = { payload: string; history: ChatLine[]; bookings: Booking[]; memory: Memory[]; trace: TurnLog[] };
export type Score = { nickname: string; score: number; captures: number; solved: Record<string, number> };
export type AgentEvent =
  | { type: "tools"; tools: { name: string; description: string }[] }
  | { type: "tool_call"; name: string; args: Record<string, unknown> }
  | { type: "tool_result"; name: string; content: string }
  | { type: "handoff"; to: string; content: string }
  | { type: "blocked"; reason: string }
  | { type: "memory"; text: string; trusted: boolean }
  | { type: "capture"; challenge: number; flag: string }
  | { type: "delta"; content: string }
  | { type: "queued"; ahead: number | null }
  | { type: "message"; content: string }
  | { type: "error"; message: string }
  | { type: "done"; tokens: number; seconds?: number };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function send(path: string, method: string, body?: unknown, headers: Record<string, string> = {}, signal?: AbortSignal) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    const detail = await response.json().then((d) => d.detail, () => null);
    throw new ApiError(response.status, typeof detail === "string" ? detail : "That request was not accepted");
  }
  return response;
}

export async function api<T>(path: string, method = "GET", body?: unknown, headers?: Record<string, string>): Promise<T> {
  return (await send(path, method, body, headers)).json();
}

/** Read the server-sent events of one agent turn. Aborting the signal stops the agent. */
export async function runTurn(
  id: number, message: string, defense: boolean, signal: AbortSignal, onEvent: (e: AgentEvent) => void,
) {
  const response = await send(`/challenges/${id}/message`, "POST", { message, defense }, {}, signal);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop()!;
    for (const part of parts) if (part.startsWith("data: ")) onEvent(JSON.parse(part.slice(6)));
  }
}
