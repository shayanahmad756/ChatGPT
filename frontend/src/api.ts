import type { Chat, ChatMessage, ChatSummary, ToolActivity } from "./types";

export type StreamEvent =
  | { type: "token"; text: string }
  | { type: "tool_start"; tool: ToolActivity }
  | { type: "tool_end"; id: string; result: string };

export interface SendMessageOptions {
  temporary?: boolean;
  history?: ChatMessage[];
  onEvent?: (event: StreamEvent) => void;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

async function getErrorMessage(response: Response): Promise<string> {
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    return `Request failed (${response.status}).`;
  }
  if (isRecord(payload) && typeof payload.detail === "string") {
    return payload.detail;
  }
  return `Request failed (${response.status}).`;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) throw new Error(await getErrorMessage(response));
  return response.json() as Promise<T>;
}

function readEventFrame(frame: string): { event: string; data: string } | null {
  let event = "message";
  const data: string[] = [];

  for (const line of frame.split(/\r?\n/)) {
    if (!line || line.startsWith(":")) continue;
    const separator = line.indexOf(":");
    const field = separator < 0 ? line : line.slice(0, separator);
    const value = separator < 0 ? "" : line.slice(separator + 1).replace(/^ /, "");
    if (field === "event") event = value;
    if (field === "data") data.push(value);
  }

  return data.length ? { event, data: data.join("\n") } : null;
}

function dispatchEvent(
  frame: string,
  onEvent: SendMessageOptions["onEvent"],
): {
  event?: string;
  payload?: Record<string, unknown>;
  error?: string;
  done: boolean;
} {
  const parsed = readEventFrame(frame);
  if (!parsed) return { done: false };

  let payload: unknown;
  try {
    payload = JSON.parse(parsed.data);
  } catch {
    throw new Error("The server returned an invalid streaming event.");
  }

  if (!isRecord(payload)) throw new Error("The server returned an invalid streaming event.");

  if (parsed.event === "token" && typeof payload.text === "string") {
    onEvent?.({ type: "token", text: payload.text });
  } else if (
    parsed.event === "tool_start" &&
    typeof payload.id === "string" &&
    typeof payload.name === "string"
  ) {
    onEvent?.({
      type: "tool_start",
      tool: {
        id: payload.id,
        name: payload.name,
        query: typeof payload.query === "string" ? payload.query : "",
        result: "",
        status: "running",
      },
    });
  } else if (parsed.event === "tool_end" && typeof payload.id === "string") {
    onEvent?.({
      type: "tool_end",
      id: payload.id,
      result: typeof payload.result === "string" ? payload.result : "",
    });
  } else if (parsed.event === "error") {
    return {
      event: parsed.event,
      payload,
      error: typeof payload.message === "string" ? payload.message : "The reply failed.",
      done: false,
    };
  }

  return { event: parsed.event, payload, done: parsed.event === "done" };
}

export const chatApi = {
  listChats(): Promise<ChatSummary[]> {
    return requestJson<ChatSummary[]>("/api/chats");
  },

  createChat(): Promise<ChatSummary> {
    return requestJson<ChatSummary>("/api/chats", { method: "POST" });
  },

  getChat(chatId: string): Promise<Chat> {
    return requestJson<Chat>(`/api/chats/${encodeURIComponent(chatId)}`);
  },

  async sendMessage(
    chatId: string,
    text: string,
    options: SendMessageOptions = {},
  ): Promise<ChatMessage> {
    const response = await fetch(`/api/chats/${encodeURIComponent(chatId)}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        temporary: options.temporary ?? false,
        history: options.temporary
          ? (options.history ?? []).map(({ role, content }) => ({ role, content }))
          : [],
      }),
    });
    if (!response.ok) throw new Error(await getErrorMessage(response));
    if (!response.body) throw new Error("The server did not start a reply stream.");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let content = "";
    let done = false;
    let streamError: string | null = null;
    const tools = new Map<string, ToolActivity>();

    function handleFrame(frame: string) {
      const event = dispatchEvent(frame, options.onEvent);
      if (event.error) streamError = event.error;
      if (event.done) done = true;
      if (!event.event || !event.payload) return;
      const { payload } = event;
      if (
        event.event === "token" &&
        typeof payload.text === "string"
      ) {
        content += payload.text;
      } else if (
        event.event === "tool_start" &&
        typeof payload.id === "string" &&
        typeof payload.name === "string"
      ) {
        tools.set(payload.id, {
          id: payload.id,
          name: payload.name,
          query: typeof payload.query === "string" ? payload.query : "",
          result: "",
          status: "running",
        });
      } else if (
        event.event === "tool_end" &&
        typeof payload.id === "string"
      ) {
        const tool = tools.get(payload.id);
        if (tool) {
          tools.set(payload.id, {
            ...tool,
            result: typeof payload.result === "string" ? payload.result : "",
            status: "complete",
          });
        }
      }
    }

    while (true) {
      const { done: streamEnded, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !streamEnded });

      let boundary = /\r?\n\r?\n/.exec(buffer);
      while (boundary) {
        const frame = buffer.slice(0, boundary.index);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        handleFrame(frame);
        boundary = /\r?\n\r?\n/.exec(buffer);
      }

      if (streamEnded) break;
    }
    if (buffer.trim()) handleFrame(buffer);
    if (streamError) throw new Error(streamError);
    if (!done) throw new Error("The reply stream ended before completion.");

    return {
      id: crypto.randomUUID(),
      role: "assistant",
      content,
      tools: [...tools.values()],
    };
  },
};
