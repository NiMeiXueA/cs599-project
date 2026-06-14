import { useEffect, useRef } from "react";
import type { ChatMessage } from "@/types";
import { Message } from "./Message";

interface ChatBoxProps {
  messages: ChatMessage[];
  isProcessing?: boolean;
}

export function ChatBox({ messages, isProcessing = false }: ChatBoxProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  // 自动滚动到底部
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <div className="flex-1 overflow-y-auto">
      {messages.length === 0 ? (
        // 空状态
        <div className="h-full flex items-center justify-center p-8">
          <div className="text-center max-w-md">
            <div className="mb-6 flex justify-center">
              <div className="w-16 h-16 rounded-full bg-secondary flex items-center justify-center">
                <svg
                  className="w-8 h-8 text-muted-foreground"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"
                  />
                </svg>
              </div>
            </div>
            <h1 className="text-2xl font-semibold mb-2">Find-Agent</h1>
            <p className="text-muted-foreground mb-6">
              学术研究代理系统 - 帮助你搜索、总结和对比学术论文
            </p>
            <div className="grid grid-cols-2 gap-3 text-sm">
              {[
                "Federated Learning 隐私保护",
                "LLM 模型压缩技术",
                "Transformer 注意力机制优化",
                "强化学习在推荐系统中的应用",
              ].map((example, i) => (
                <button
                  key={i}
                  className="p-3 rounded-lg border border-border hover:bg-muted/50 transition-colors text-left"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        // 消息列表
        <div className="divide-y divide-border">
          {messages.map((message) => (
            <Message key={message.id} message={message} />
          ))}

          {/* 处理中提示 */}
          {isProcessing && (
            <div className="flex gap-4 p-4 bg-muted/30">
              <div className="flex-shrink-0">
                <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center">
                  <svg
                    className="w-5 h-5 animate-pulse"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z"
                    />
                  </svg>
                </div>
              </div>
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <div className="w-2 h-2 rounded-full bg-primary animate-bounce [animation-delay:-0.3s]" />
                <div className="w-2 h-2 rounded-full bg-primary animate-bounce [animation-delay:-0.15s]" />
                <div className="w-2 h-2 rounded-full bg-primary animate-bounce" />
                <span className="ml-2">研究进行中...</span>
              </div>
            </div>
          )}
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
