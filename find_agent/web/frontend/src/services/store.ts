import { create } from "zustand";
import type { ChatMessage, Session } from "@/types";

interface ResearchState {
  // 当前会话
  currentSessionId: string | null;
  messages: ChatMessage[];
  isProcessing: boolean;

  // 历史会话
  sessions: Session[];

  // 操作
  setCurrentSessionId: (id: string | null) => void;
  addMessage: (message: ChatMessage) => void;
  setMessages: (messages: ChatMessage[]) => void;
  setProcessing: (processing: boolean) => void;
  setSessions: (sessions: Session[]) => void;
  clearMessages: () => void;
}

export const useResearchStore = create<ResearchState>((set) => ({
  currentSessionId: null,
  messages: [],
  isProcessing: false,
  sessions: [],

  setCurrentSessionId: (id) => set({ currentSessionId: id }),

  addMessage: (message) => {
    console.log("Store addMessage:", message);
    console.log("Current messages before:", useResearchStore.getState().messages);
    set((state) => {
      const newMessages = [...state.messages, message];
      console.log("New messages after:", newMessages);
      return { messages: newMessages };
    });
  },

  setMessages: (messages) => set({ messages }),

  setProcessing: (processing) => set({ isProcessing: processing }),

  setSessions: (sessions) => set({ sessions }),

  clearMessages: () => set({ messages: [], currentSessionId: null }),
}));
