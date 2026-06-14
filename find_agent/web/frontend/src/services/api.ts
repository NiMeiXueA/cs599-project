/** API 服务 */
const API_BASE = "/api/v1";

import type { Session } from "../types";

export interface CreateResearchRequest {
  query: string;
  domain?: string;
  max_papers?: number;
}

export interface CreateResearchResponse {
  task_id: string;
  status: string;
  message: string;
}

export interface TaskStatusResponse {
  task_id: string;
  status: string;
  query: string;
  created_at: string;
  updated_at: string;
  result?: any;
  paper_count: number;
  error?: string;
}

export type { Session };

export interface SessionListResponse {
  sessions: Session[];
  total: number;
}

/** 创建研究任务 */
export async function createResearchTask(
  request: CreateResearchRequest,
): Promise<CreateResearchResponse> {
  const response = await fetch(`${API_BASE}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    throw new Error(`Failed to create task: ${response.statusText}`);
  }

  return response.json();
}

/** 获取任务状态 */
export async function getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
  const response = await fetch(`${API_BASE}/research/${taskId}`);

  if (!response.ok) {
    throw new Error(`Failed to get task status: ${response.statusText}`);
  }

  return response.json();
}

/** 获取历史会话 */
export async function getHistory(limit: number = 50): Promise<SessionListResponse> {
  const response = await fetch(`${API_BASE}/history?limit=${limit}`);

  if (!response.ok) {
    throw new Error(`Failed to get history: ${response.statusText}`);
  }

  return response.json();
}

export interface SessionDetailResponse {
  id: string;
  query: string;
  status: string;
  created_at: string;
  updated_at: string;
  messages: Array<{
    type: string;
    content: string;
    papers?: any[];
    timestamp: string;
  }>;
  paper_count: number;
}

/** 获取会话详情 */
export async function getSessionDetail(sessionId: string): Promise<SessionDetailResponse> {
  const response = await fetch(`${API_BASE}/history/${sessionId}`);

  if (!response.ok) {
    throw new Error(`Failed to get session detail: ${response.statusText}`);
  }

  return response.json();
}

/** 删除会话 */
export async function deleteSession(sessionId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/history/${sessionId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(`Failed to delete session: ${response.statusText}`);
  }
}

/** 清除记忆 */
export async function clearMemory(): Promise<void> {
  const response = await fetch(`${API_BASE}/memory`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(`Failed to clear memory: ${response.statusText}`);
  }
}

/** WebSocket 连接 URL */
export function getWebSocketUrl(taskId: string): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host;
  return `${protocol}//${host}${API_BASE}/ws/research/${taskId}`;
}
