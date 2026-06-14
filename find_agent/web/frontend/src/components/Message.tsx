import ReactMarkdown from "react-markdown";
import type { ChatMessage, Paper } from "@/types";
import { cn, formatTime } from "@/lib/utils";

interface MessageProps {
  message: ChatMessage;
}

export function Message({ message }: MessageProps) {
  const isUser = message.type === "user";
  const isError = message.type === "error";
  const isSystem = message.type === "system";

  return (
    <div
      className={cn(
        "flex gap-4 p-4",
        isUser ? "bg-background" : "bg-muted/30",
      )}
    >
      <div className="flex-shrink-0">
        {isUser ? (
          <div className="w-8 h-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-sm font-medium">
            你
          </div>
        ) : (
          <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center">
            <svg
              className="w-5 h-5"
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
        )}
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-baseline justify-between gap-2 mb-1">
          <span className="font-medium text-sm">
            {isUser ? "你" : isError ? "错误" : "研究助手"}
          </span>
          <span className="text-xs text-muted-foreground">
            {formatTime(message.timestamp)}
          </span>
        </div>

        <div
          className={cn(
            "text-sm leading-relaxed",
            isError && "text-destructive",
            isSystem && "text-muted-foreground italic",
          )}
        >
          {message.content && (
            <div className="markdown-body prose prose-sm max-w-none">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          )}

          {message.papers && message.papers.length > 0 && (
            <div className="mt-4 space-y-3">
              <p className="text-sm font-medium">找到 {message.papers.length} 篇相关论文：</p>
              {message.papers.map((paper) => (
                <PaperCard key={paper.id} paper={paper} />
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

interface PaperCardProps {
  paper: Paper;
}

function PaperCard({ paper }: PaperCardProps) {
  const authors = paper.authors ?? [];
  const hasUrl = paper.url && paper.url.trim() !== "";

  const titleElement = hasUrl ? (
    <a
      href={paper.url}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-sm hover:underline transition-colors"
      style={{ color: "hsl(221.2, 83.2%, 53.3%)" }}
    >
      {paper.title}
    </a>
  ) : (
    <span className="font-medium text-sm">{paper.title}</span>
  );

  return (
    <div className="p-3 bg-background rounded-lg border border-border hover:border-primary/50 transition-colors">
      {titleElement}
      <div className="text-xs text-muted-foreground mt-1">
        {authors.slice(0, 3).join(", ")}
        {authors.length > 3 && " 等"} · {paper.venue} · {paper.year}
      </div>
      {(paper.citation_count ?? 0) > 0 && (
        <div className="text-xs text-muted-foreground mt-1">
          引用数: {paper.citation_count}
        </div>
      )}
    </div>
  );
}
