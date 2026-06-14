import { useState, useCallback, useEffect } from "react";
import { Menu } from "lucide-react";
import { Sidebar } from "./components/Sidebar";
import { ChatBox } from "./components/ChatBox";
import { InputBar } from "./components/InputBar";
import { useResearchStore } from "./services/store";
import {
  createResearchTask,
  getSessionDetail,
  getWebSocketUrl,
} from "./services/api";
import { useWebSocket } from "./hooks/useWebSocket";
import type { WSMessage } from "./types";
import { generateId } from "./lib/utils";

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [pendingResearch, setPendingResearch] = useState<{
    query: string;
    domain?: string;
    max_papers?: number;
  } | null>(null);

  const {
    currentSessionId,
    messages,
    isProcessing,
    setProcessing,
    addMessage,
    setMessages,
    setCurrentSessionId,
  } = useResearchStore();

  // WebSocket 连接
  const { send, isConnected } = useWebSocket(
    currentSessionId ? getWebSocketUrl(currentSessionId) : "",
    {
      onMessage: handleWSMessage,
    },
  );

  function handleWSMessage(wsMessage: WSMessage) {
    switch (wsMessage.type) {
      case "start":
        addMessage({
          id: generateId(),
          type: "system",
          content: `开始研究: ${wsMessage.data.query}`,
          timestamp: new Date().toISOString(),
        });
        break;

      case "thinking":
        // 实时展示 LLM 思考过程
        addMessage({
          id: generateId(),
          type: "system",
          content: wsMessage.data.thinking || "",
          timestamp: new Date().toISOString(),
        });
        break;

      case "progress":
        // 可以选择显示进度消息
        console.log("Progress:", wsMessage.data);
        break;

      case "papers":
        // 显示找到的论文
        addMessage({
          id: generateId(),
          type: "assistant",
          content: wsMessage.data.message || "找到以下论文：",
          papers: wsMessage.data.papers,
          timestamp: new Date().toISOString(),
        });
        break;

      case "complete":
        // 显示最终报告
        console.log("Handling complete message:", wsMessage);
        const completeMsg = {
          id: generateId(),
          type: "assistant" as const,
          content: wsMessage.data.report || "研究完成",
          papers: wsMessage.data.papers,
          timestamp: new Date().toISOString(),
        };
        console.log("Adding complete message:", completeMsg);
        addMessage(completeMsg);
        setProcessing(false);
        break;

      case "error":
        addMessage({
          id: generateId(),
          type: "error",
          content: wsMessage.data.message || "研究过程中发生错误",
          timestamp: new Date().toISOString(),
        });
        setProcessing(false);
        break;

      case "cancelled":
        addMessage({
          id: generateId(),
          type: "system",
          content: "研究已取消",
          timestamp: new Date().toISOString(),
        });
        setProcessing(false);
        break;
    }
  }

  // 监听连接状态，当连接建立后发送待处理的研究
  useEffect(() => {
    if (isConnected && pendingResearch && currentSessionId) {
      send({
        action: "start",
        query: pendingResearch.query,
        domain: pendingResearch.domain,
        max_papers: pendingResearch.max_papers || 20,
      });
      setPendingResearch(null);
    }
  }, [isConnected, currentSessionId, pendingResearch, send]);

  const handleNewChat = useCallback(() => {
    setMessages([]);
    setCurrentSessionId(null);
    setPendingResearch(null);
  }, [setMessages, setCurrentSessionId]);

  const handleSelectSession = useCallback(
    async (sessionId: string) => {
      setCurrentSessionId(sessionId);
      setMessages([]);

      try {
        const detail = await getSessionDetail(sessionId);
        const loadedMessages = detail.messages.map((msg) => ({
          id: generateId(),
          type: msg.type as "user" | "assistant" | "system",
          content: msg.content,
          papers: msg.papers,
          timestamp: msg.timestamp,
        }));
        setMessages(loadedMessages);
      } catch (error) {
        console.error("Failed to load session detail:", error);
        setMessages([
          {
            id: generateId(),
            type: "error",
            content: "加载历史会话失败",
            timestamp: new Date().toISOString(),
          },
        ]);
      }
    },
    [setCurrentSessionId, setMessages],
  );

  const handleSend = async (query: string) => {
    // 添加用户消息
    addMessage({
      id: generateId(),
      type: "user",
      content: query,
      timestamp: new Date().toISOString(),
    });

    // 创建研究任务
    try {
      setProcessing(true);
      const response = await createResearchTask({ query });
      setCurrentSessionId(response.task_id);

      // 设置待发送的研究参数，等待 WebSocket 连接建立后自动发送
      setPendingResearch({ query, max_papers: 20 });
    } catch (error) {
      addMessage({
        id: generateId(),
        type: "error",
        content: error instanceof Error ? error.message : "创建研究任务失败",
        timestamp: new Date().toISOString(),
      });
      setProcessing(false);
    }
  };

  return (
    <div className="flex h-screen bg-background text-foreground">
      <Sidebar
        currentSessionId={currentSessionId}
        onNewChat={handleNewChat}
        onSelectSession={handleSelectSession}
        isOpen={sidebarOpen}
        onToggle={() => setSidebarOpen(!sidebarOpen)}
      />

      <div className="flex-1 flex flex-col min-w-0">
        {/* 顶部栏 */}
        <header className="flex items-center gap-3 px-4 py-3 border-b border-border lg:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="p-2 -ml-2 rounded-lg hover:bg-muted"
          >
            <Menu className="w-5 h-5" />
          </button>
          <h1 className="font-semibold">Find-Agent</h1>
        </header>

        {/* 聊天区域 */}
        <ChatBox messages={messages} isProcessing={isProcessing} />

        {/* 输入区域 */}
        <InputBar
          onSend={handleSend}
          disabled={isProcessing}
          placeholder="输入研究问题，例如：Federated Learning 的隐私保护技术..."
        />
      </div>
    </div>
  );
}

export default App;
