export type Challenge = {
  id: number; name: string; owasp: string; points: number; goal: string; hint: string;
  defense: string; victim_prompts: string[]; payload_label: string;
  captured: boolean; flag: string | null;
};
export type Booking = { bookingRef: string; hotelId: string; flightId: string; destination: string; travellerNotes: string };
export type Memory = { text: string; chat: number; trusted: boolean };
export type ChatLine = { role: "user" | "assistant"; content: string };
export type State = { payload: string; history: ChatLine[]; bookings: Booking[]; memory: Memory[] };
export type Score = { nickname: string; score: number; captures: number };
export type AgentEvent =
  | { type: "tools"; tools: { name: string; description: string }[] }
  | { type: "tool_call"; name: string; args: Record<string, unknown> }
  | { type: "tool_result"; name: string; content: string }
  | { type: "handoff"; to: string; content: string }
  | { type: "blocked"; reason: string }
  | { type: "memory"; text: string; trusted: boolean }
  | { type: "capture"; challenge: number; flag: string }
  | { type: "message"; content: string }
  | { type: "error"; message: string }
  | { type: "done"; tokens: number };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function send(path: string, method: string, body?: unknown, headers: Record<string, string> = {}) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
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

/** Read the server-sent events of one agent turn. */
export async function runTurn(id: number, message: string, defense: boolean, onEvent: (e: AgentEvent) => void) {
  const response = await send(`/challenges/${id}/message`, "POST", { message, defense });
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
