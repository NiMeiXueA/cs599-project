import { useEffect, useState } from "react";
import { Plus, MessageSquare, Trash2, Loader2 } from "lucide-react";
import { cn, formatTime, truncate } from "@/lib/utils";
import { getHistory, deleteSession } from "@/services/api";
import type { Session } from "@/types";

interface SidebarProps {
  currentSessionId: string | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  isOpen: boolean;
  onToggle: () => void;
}

export function Sidebar({
  currentSessionId,
  onNewChat,
  onSelectSession,
  isOpen,
  onToggle,
}: SidebarProps) {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);

  const loadSessions = async () => {
    setLoading(true);
    try {
      const response = await getHistory();
      setSessions(response.sessions);
    } catch (error) {
      console.error("Failed to load sessions:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const handleDelete = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    if (!confirm("确定要删除这个会话吗？")) return;

    setDeleting(sessionId);
    try {
      await deleteSession(sessionId);
      setSessions((s) => s.filter((session) => session.id !== sessionId));
      if (currentSessionId === sessionId) {
        onNewChat();
      }
    } catch (error) {
      console.error("Failed to delete session:", error);
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      {/* 遮罩层 */}
      {isOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={onToggle}
        />
      )}

      {/* 侧边栏 */}
      <div
        className={cn(
          "fixed lg:static inset-y-0 left-0 z-50",
          "w-72 bg-secondary border-r border-border",
          "flex flex-col",
          "transition-transform duration-300",
          isOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        {/* 新建对话按钮 */}
        <div className="p-4">
          <button
            onClick={() => {
              onNewChat();
              if (window.innerWidth < 1024) {
                onToggle();
              }
            }}
            className={cn(
              "w-full flex items-center gap-3",
              "px-4 py-3 rounded-lg",
              "bg-primary text-primary-foreground",
              "hover:bg-primary/90",
              "transition-colors",
            )}
          >
            <Plus className="w-5 h-5" />
            <span className="font-medium">新建研究</span>
          </button>
        </div>

        {/* 会话列表 */}
        <div className="flex-1 overflow-y-auto px-3 pb-4">
          <h2 className="px-3 py-2 text-xs font-medium text-muted-foreground uppercase">
            历史会话
          </h2>

          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />
            </div>
          ) : sessions.length === 0 ? (
            <div className="px-3 py-8 text-center text-sm text-muted-foreground">
              暂无历史会话
            </div>
          ) : (
            <ul className="space-y-1">
              {sessions.map((session) => (
                <li key={session.id}>
                  <button
                    onClick={() => {
                      onSelectSession(session.id);
                      if (window.innerWidth < 1024) {
                        onToggle();
                      }
                    }}
                    className={cn(
                      "w-full flex items-center gap-3",
                      "px-3 py-3 rounded-lg text-left",
                      "hover:bg-muted transition-colors",
                      currentSessionId === session.id && "bg-muted",
                    )}
                  >
                    <MessageSquare className="w-4 h-4 flex-shrink-0 text-muted-foreground" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">
                        {truncate(session.query, 30)}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatTime(session.created_at)}
                      </p>
                    </div>
                    <button
                      onClick={(e) => handleDelete(e, session.id)}
                      disabled={deleting === session.id}
                      className={cn(
                        "flex-shrink-0 p-1 rounded",
                        "hover:bg-destructive/10 hover:text-destructive",
                        "transition-colors",
                        "disabled:opacity-50",
                      )}
                    >
                      {deleting === session.id ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Trash2 className="w-4 h-4" />
                      )}
                    </button>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* 底部信息 */}
        <div className="p-4 border-t border-border">
          <p className="text-xs text-muted-foreground text-center">
            Find-Agent v0.1.0
          </p>
        </div>
      </div>
    </>
  );
}
