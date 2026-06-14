/** 论文模型 */
export interface Paper {
  id: string;
  title: string;
  authors: string[];
  year: number;
  venue: string;
  url: string;
  abstract: string;
  citation_count: number;
  journal_rating?: string;
}

/** 研究结果 */
export interface ResearchResult {
  query: string;
  report: string;
  papers: Paper[];
  papers_found: number;
  papers_processed: number;
  iterations: number;
  duration: number;
  success: boolean;
}

/** 会话 */
export interface Session {
  id: string;
  query: string;
  status: "processing" | "completed" | "error";
  created_at: string;
  updated_at: string;
  result?: ResearchResult;
  paper_count: number;
}

/** 消息类型 */
export type MessageType = "user" | "assistant" | "system" | "error";

/** 聊天消息 */
export interface ChatMessage {
  id: string;
  type: MessageType;
  content: string;
  papers?: Paper[];
  timestamp: string;
}

/** WebSocket 消息类型 */
export type WSMessageType = "start" | "progress" | "papers" | "complete" | "error" | "cancelled" | "thinking";

/** WebSocket 消息 */
export interface WSMessage {
  type: WSMessageType;
  data: {
    query?: string;
    domain?: string;
    max_papers?: number;
    stage?: string;
    message?: string;
    papers?: Paper[];
    report?: string;
    thinking?: string;
    node?: string;
    [key: string]: any;
  };
}
