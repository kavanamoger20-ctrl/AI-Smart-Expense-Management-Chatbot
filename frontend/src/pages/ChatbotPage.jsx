import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  BarChart3,
  Bot,
  Calculator,
  Mic,
  MicOff,
  PiggyBank,
  PlusCircle,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
  User,
  Wallet,
} from "lucide-react";
import { api } from "../lib/api";
import { generateClientMessageId } from "../lib/format";
import { invalidateAllFinanceQueries } from "../lib/queryInvalidation";
import ChatCards from "../components/chat/ChatCards";
import QuickActionModal from "../components/chat/QuickActionModal";

const SUGGESTED_QUESTIONS = [
  "I spent ₹250 on dinner",
  "How much did I spend this week?",
  "Where am I spending the most?",
  "Compare this month with last month",
  "Can I afford headphones worth ₹2,500?",
  "I have ₹3,000 left for the next 15 days. Help me manage it.",
  "How can I save ₹2,000 next month?",
];

export default function ChatbotPage() {
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [pendingMessages, setPendingMessages] = useState([]);
  const [lastFailedAttempt, setLastFailedAttempt] = useState(null);
  const [actionError, setActionError] = useState("");
  const [modalAction, setModalAction] = useState(null);
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef(null);
  const bottomRef = useRef(null);

  const SpeechRecognitionAPI =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

  const toggleVoiceInput = () => {
    if (!SpeechRecognitionAPI) return;
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const recognition = new SpeechRecognitionAPI();
    recognition.lang = "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
  };

  const {
    data: history = [],
    isLoading: historyLoading,
    isError: historyError,
    refetch: refetchHistory,
  } = useQuery({
    queryKey: ["chat-history"],
    queryFn: () => api.chat.history(60),
  });

  const sendMutation = useMutation({
    mutationFn: ({ text, clientMessageId }) => api.chat.send(text, clientMessageId),
    onSuccess: async (res, variables) => {
      setLastFailedAttempt(null);
      setPendingMessages([]);
      await queryClient.invalidateQueries({ queryKey: ["chat-history"] });
      if (res?.action_taken || (res?.cards && res.cards.length > 0)) {
        await invalidateAllFinanceQueries(queryClient);
      }
      // If history failed to store or local echo is needed, invalidate covers it.
      void variables;
    },
    onError: (err, variables) => {
      setPendingMessages([]);
      setLastFailedAttempt({
        text: variables.text,
        clientMessageId: variables.clientMessageId,
        error: err.message || "Could not reach assistant.",
      });
    },
  });

  const clearMutation = useMutation({
    mutationFn: () => api.chat.clear(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["chat-history"] });
    },
  });

  const allMessages = [...history, ...pendingMessages];

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [allMessages.length, sendMutation.isPending]);

  const dispatchMessage = (rawText, existingClientMsgId = null) => {
    const text = rawText.trim();
    if (!text || sendMutation.isPending) return;
    const clientMessageId = existingClientMsgId || generateClientMessageId();
    setInput("");
    setLastFailedAttempt(null);
    setPendingMessages([
      {
        id: `pending-${clientMessageId}`,
        role: "user",
        content: text,
        cards: [],
      },
    ]);
    sendMutation.mutate({ text, clientMessageId });
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      dispatchMessage(input);
    }
  };

  const handleUndoTransaction = async (txId) => {
    setActionError("");
    try {
      await api.finance.deleteTransaction(txId);
      await invalidateAllFinanceQueries(queryClient);
      await queryClient.invalidateQueries({ queryKey: ["chat-history"] });
    } catch (err) {
      setActionError(err.message || "Could not undo transaction (it may already be deleted).");
    }
  };

  const handleChangeCategory = async (txId, category) => {
    setActionError("");
    try {
      await api.finance.updateTransaction(txId, { category });
      await invalidateAllFinanceQueries(queryClient);
      await queryClient.invalidateQueries({ queryKey: ["chat-history"] });
    } catch (err) {
      setActionError(err.message || "Could not update category.");
    }
  };

  const handleEditTransaction = async (txId, updates) => {
    setActionError("");
    try {
      await api.finance.updateTransaction(txId, updates);
      await invalidateAllFinanceQueries(queryClient);
      await queryClient.invalidateQueries({ queryKey: ["chat-history"] });
    } catch (err) {
      setActionError(err.message || "Could not update transaction.");
    }
  };

  const handleConfirmDelete = () => {
    dispatchMessage("Yes, confirm delete that transaction.");
  };

  return (
    <div className="flex flex-col h-[calc(100vh-8.5rem)] md:h-[calc(100vh-3rem)] bg-white rounded-3xl border border-slate-200/80 shadow-card overflow-hidden">
      {/* Header */}
      <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between bg-white">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-mint-500 to-mint-600 text-white flex items-center justify-center shadow-sm">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold text-base text-charcoal flex items-center gap-2">
              SpendSense AI Assistant
              <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-mint-50 text-mint-700">
                Live DB Grounded
              </span>
            </h1>
            <p className="text-xs text-slate-500">
              Record expenses, check budgets, run Survival Mode & simulate purchases
            </p>
          </div>
        </div>
        {history.length > 0 && (
          <button
            type="button"
            onClick={() => clearMutation.mutate()}
            disabled={clearMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Clear Chat
          </button>
        )}
      </div>

      {/* 6 Quick-Action Buttons */}
      <div className="px-4 py-2.5 border-b border-slate-100 bg-slate-50/70 flex items-center gap-2 overflow-x-auto">
        <button
          type="button"
          onClick={() => setModalAction("add_expense")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-mint-500 hover:bg-mint-50/60 shrink-0 transition"
        >
          <PlusCircle className="w-3.5 h-3.5 text-mint-600" />
          Add Expense
        </button>
        <button
          type="button"
          onClick={() => dispatchMessage("What is my current balance and monthly summary?")}
          disabled={sendMutation.isPending}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-mint-500 hover:bg-mint-50/60 shrink-0 transition"
        >
          <Wallet className="w-3.5 h-3.5 text-mint-600" />
          Check Balance
        </button>
        <button
          type="button"
          onClick={() => dispatchMessage("Analyse my spending, compare with last month, and list unnecessary expenses.")}
          disabled={sendMutation.isPending}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-lavender-500 hover:bg-lavender-50 shrink-0 transition"
        >
          <BarChart3 className="w-3.5 h-3.5 text-lavender-600" />
          Analyse Spending
        </button>
        <button
          type="button"
          onClick={() => setModalAction("survival")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-lavender-500 hover:bg-lavender-50 shrink-0 transition"
        >
          <ShieldAlert className="w-3.5 h-3.5 text-lavender-600" />
          Money Survival Mode
        </button>
        <button
          type="button"
          onClick={() => setModalAction("simulate")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-mint-500 hover:bg-mint-50/60 shrink-0 transition"
        >
          <Calculator className="w-3.5 h-3.5 text-mint-600" />
          Purchase Simulation
        </button>
        <button
          type="button"
          onClick={() => setModalAction("savings")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium bg-white border border-slate-200 text-charcoal hover:border-mint-500 hover:bg-mint-50/60 shrink-0 transition"
        >
          <PiggyBank className="w-3.5 h-3.5 text-mint-600" />
          Savings Suggestions
        </button>
      </div>

      {/* Messages Feed */}
      <div className="flex-1 overflow-y-auto px-4 md:px-6 py-5 space-y-5 bg-[#F7F9FB]/60">
        {historyLoading && (
          <div className="flex items-center justify-center py-12 text-sm text-slate-400">
            Loading your conversation...
          </div>
        )}

        {historyError && (
          <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm text-rose-700 flex items-center justify-between">
            <span>Could not load chat history.</span>
            <button
              type="button"
              onClick={() => refetchHistory()}
              className="px-3 py-1 rounded-lg bg-white border border-rose-200 text-xs font-medium"
            >
              Retry
            </button>
          </div>
        )}

        {!historyLoading && !historyError && allMessages.length === 0 && (
          <div className="max-w-lg mx-auto text-center py-8 space-y-4">
            <div className="w-14 h-14 mx-auto rounded-2xl bg-mint-50 text-mint-600 flex items-center justify-center">
              <Sparkles className="w-7 h-7" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-charcoal">Hi! I&apos;m SpendSense AI</h2>
              <p className="text-sm text-slate-500 mt-1">
                Tell me what you spent, ask how much is left in your budget, or test if you can afford a purchase.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2 pt-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => dispatchMessage(q)}
                  className="px-3 py-1.5 rounded-full text-xs font-medium bg-white border border-slate-200 text-slate-700 hover:border-mint-500 hover:bg-mint-50 transition shadow-xs"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {allMessages.map((msg) => {
          const isUser = msg.role === "user";
          return (
            <div
              key={msg.id}
              className={`flex items-start gap-3 ${isUser ? "justify-end" : "justify-start"}`}
            >
              {!isUser && (
                <div className="w-8 h-8 rounded-xl bg-mint-500 text-white flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div className={`max-w-[85%] md:max-w-[75%] space-y-2 ${isUser ? "items-end" : "items-start"}`}>
                <div
                  className={`px-4 py-2.5 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
                    isUser
                      ? "bg-charcoal text-white rounded-tr-sm shadow-sm"
                      : "bg-white text-charcoal border border-slate-200/80 rounded-tl-sm shadow-card"
                  }`}
                >
                  {msg.content}
                </div>

                {!isUser && msg.cards?.length > 0 && (
                  <ChatCards
                    cards={msg.cards}
                    onUndoTransaction={handleUndoTransaction}
                    onChangeCategory={handleChangeCategory}
                    onEditTransaction={handleEditTransaction}
                    onConfirmDelete={handleConfirmDelete}
                  />
                )}
              </div>

              {isUser && (
                <div className="w-8 h-8 rounded-xl bg-lavender-100 text-lavender-600 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          );
        })}

        {sendMutation.isPending && (
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-xl bg-mint-500 text-white flex items-center justify-center shrink-0">
              <Bot className="w-4 h-4" />
            </div>
            <div className="px-4 py-3 rounded-2xl rounded-tl-sm bg-white border border-slate-200/80 shadow-card flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-mint-500 animate-bounce" style={{ animationDelay: "0ms" }} />
              <span className="w-2 h-2 rounded-full bg-lavender-500 animate-bounce" style={{ animationDelay: "150ms" }} />
              <span className="w-2 h-2 rounded-full bg-mint-500 animate-bounce" style={{ animationDelay: "300ms" }} />
            </div>
          </div>
        )}

        {actionError && (
          <div className="p-3 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between gap-3">
            <span>{actionError}</span>
            <button
              type="button"
              onClick={() => setActionError("")}
              className="text-rose-600 hover:underline font-medium shrink-0"
            >
              Dismiss
            </button>
          </div>
        )}

        {lastFailedAttempt && (
          <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>Failed to send &ldquo;{lastFailedAttempt.text}&rdquo;: {lastFailedAttempt.error}</span>
            </div>
            <button
              type="button"
              onClick={() =>
                dispatchMessage(lastFailedAttempt.text, lastFailedAttempt.clientMessageId)
              }
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-rose-200 font-medium hover:bg-rose-100 shrink-0"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Retry
            </button>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Contextual Suggestion Strip when messages exist */}
      {allMessages.length > 0 && (
        <div className="px-4 py-2 bg-white border-t border-slate-100 flex items-center gap-2 overflow-x-auto">
          {SUGGESTED_QUESTIONS.slice(0, 4).map((q) => (
            <button
              key={q}
              type="button"
              disabled={sendMutation.isPending}
              onClick={() => dispatchMessage(q)}
              className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-slate-50 border border-slate-200 text-slate-600 hover:border-mint-500 hover:text-mint-700 shrink-0 transition"
            >
              {q}
            </button>
          ))}
        </div>
      )}

      {/* Composer */}
      <div className="p-3.5 bg-white border-t border-slate-100">
        <div className="flex items-end gap-2.5 bg-slate-50 border border-slate-200 rounded-2xl px-3.5 py-2 focus-within:ring-2 focus-within:ring-mint-500 focus-within:border-mint-500 transition">
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={sendMutation.isPending}
            placeholder="Ask anything or type an expense like 'I spent ₹150 on lunch'..."
            className="flex-1 bg-transparent resize-none text-sm text-charcoal placeholder:text-slate-400 focus:outline-none py-1.5 max-h-28"
          />
          {SpeechRecognitionAPI && (
            <button
              type="button"
              onClick={toggleVoiceInput}
              disabled={sendMutation.isPending}
              title={listening ? "Stop voice input" : "Speak expense"}
              aria-label={listening ? "Stop voice input" : "Speak expense"}
              className={`p-2.5 rounded-xl transition shrink-0 ${
                listening
                  ? "bg-rose-100 text-rose-600"
                  : "text-slate-500 hover:text-charcoal hover:bg-slate-200/70"
              }`}
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
          )}
          <button
            type="button"
            disabled={sendMutation.isPending || !input.trim()}
            onClick={() => dispatchMessage(input)}
            className="p-2.5 rounded-xl bg-mint-500 text-white hover:bg-mint-600 disabled:opacity-40 disabled:cursor-not-allowed transition shrink-0 shadow-xs"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>

      <QuickActionModal
        actionType={modalAction}
        onClose={() => setModalAction(null)}
        onSubmitPrompt={(prompt) => dispatchMessage(prompt)}
      />
    </div>
  );
}
