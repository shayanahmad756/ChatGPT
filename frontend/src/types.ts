export type MessageRole = "user" | "assistant";

export interface ToolActivity {
  id: string;
  name: string;
  query: string;
  result: string;
  status?: "running" | "complete";
}

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  tools: ToolActivity[];
}

export interface ChatSummary {
  id: string;
  title: string;
  updatedAt: number;
}

export interface Chat extends ChatSummary {
  messages: ChatMessage[];
}
