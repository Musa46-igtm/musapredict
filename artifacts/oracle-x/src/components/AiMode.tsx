import React, { useState, useRef, useEffect } from "react";
import { useTheme } from "@/context/ThemeContext";
import { Send, Bot, User, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

declare global {
  interface Window {
    puter?: { ai?: { chat: (messages: Array<{ role: string; content: string }>) => Promise<unknown> } };
  }
}

interface Message {
  role: "user" | "assistant";
  content: string;
}

const SYSTEM_PROMPT = "You are Musa AI, a football question-answering assistant. Answer questions about football concepts, model methodology, and user-provided match context clearly and honestly. The numerical engine provides match outcome estimates. Keep your analysis focused on football and do not recommend wagers or betting markets. Never invent current facts, injuries, odds, standings, or results. If live data is needed but not supplied, say so. Keep responses concise and useful.";

export function AiMode() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const { theme } = useTheme();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userMsg: Message = { role: "user", content: input.trim() };
    const newMessages = [...messages, userMsg];
    setMessages(newMessages);
    setInput("");
    setIsLoading(true);

    try {
      const chat = window.puter?.ai?.chat;
      if (!chat) throw new Error("Puter AI is still loading.");
      const response = await chat([{ role: "system", content: SYSTEM_PROMPT }, ...newMessages]);
      const payload = response as { message?: { content?: string }; content?: string } | string;
      const text = typeof payload === "string" ? payload : payload?.message?.content || payload?.content;
      setMessages((prev) => [...prev, { role: "assistant", content: text?.trim() || "AI did not return an answer. Please try again." }]);
    } catch {
      setMessages((prev) => [...prev, { role: "assistant", content: "AI is still loading or unavailable. Please try again; predictions remain numerical-only." }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[600px] max-h-[80vh] w-full max-w-4xl mx-auto rounded-2xl border border-border bg-card/40 backdrop-blur-xl shadow-2xl overflow-hidden relative">
      <div className="px-4 py-2 bg-primary/10 border-b border-primary/20 text-center">
        <p className="text-primary text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-2">
          <Sparkles className="w-3.5 h-3.5" />
          Ask questions only · predictions stay numerical
        </p>
      </div>

      <div className="flex-1 overflow-y-auto p-4 sm:p-6 custom-scrollbar space-y-6">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-4">
            <div className="w-16 h-16 rounded-full bg-primary/10 border border-primary/20 flex items-center justify-center mb-4">
              <Bot className="w-8 h-8 text-primary" />
            </div>
            <h3 className="text-lg font-bold text-foreground mb-2">Ask Musa AI</h3>
            <p className="text-muted-foreground text-sm max-w-sm">Ask questions about football, the model, calibration, or the numbers shown in a prediction.</p>
          </div>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className={cn("flex w-full", msg.role === "user" ? "justify-end" : "justify-start")}>
              <div className={cn(
                "max-w-[85%] sm:max-w-[75%] rounded-2xl px-5 py-3.5 text-sm sm:text-base leading-relaxed",
                msg.role === "user"
                  ? "bg-primary text-primary-foreground font-medium rounded-tr-sm"
                  : "bg-foreground/5 border border-border text-foreground rounded-tl-sm"
              )}>
                <div className="flex items-start gap-3">
                  {msg.role === "assistant" && <Bot className="w-5 h-5 text-primary shrink-0 mt-0.5" />}
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
              </div>
            </div>
          ))
        )}

        {isLoading && (
          <div className="flex w-full justify-start">
            <div className="bg-foreground/5 border border-border text-foreground rounded-2xl rounded-tl-sm px-5 py-4">
              <div className="flex gap-1.5 items-center h-5">
                <span className="w-2 h-2 rounded-full bg-primary/60 animate-bounce [animation-delay:-0.3s]"></span>
                <span className="w-2 h-2 rounded-full bg-primary/60 animate-bounce [animation-delay:-0.15s]"></span>
                <span className="w-2 h-2 rounded-full bg-primary/60 animate-bounce"></span>
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="p-4 border-t border-border bg-background/50">
        <div className="relative flex items-center">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Type your message..."
            className="w-full bg-foreground/5 border border-border rounded-xl pl-4 pr-12 py-3.5 text-sm text-foreground focus:outline-none focus:border-primary/50 focus:ring-1 focus:ring-primary/50 transition-all placeholder:text-muted-foreground"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isLoading}
            className="absolute right-2 p-2 rounded-lg text-primary hover:bg-primary/10 disabled:opacity-50 disabled:hover:bg-transparent transition-colors"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
