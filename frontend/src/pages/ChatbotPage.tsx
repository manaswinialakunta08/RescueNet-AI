import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { AlertCircle, Bot, Loader2, MapPin, Send, Trash2, User } from 'lucide-react';
import { SAAS_EASE } from '../components/motion/SaaSMotion';
import { useRescueNet } from '../context/RescueNetContext';
import { sendChatQuery } from '../services/chatService';

const STARTER_PROMPTS = [
  'Is it safe to travel during heavy rain?',
  'Which emergency numbers should I call in Telangana?',
  'Explain the archived rainfall and river data',
  'How should I prepare my household for flooding?',
];

export const ChatbotPage: React.FC = () => {
  const {
    selectedLocation,
    analysisResult,
    chatMessages,
    addChatMessage,
    clearChat,
  } = useRescueNet();
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === 'function') {
      endRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages, sending]);

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text || sending) return;

    setSendError(null);
    const userMsg = {
      id: crypto.randomUUID(),
      role: 'user' as const,
      content: text,
      timestamp: new Date().toISOString(),
    };
    addChatMessage(userMsg);
    if (!overrideText) setInput('');
    setSending(true);

    try {
      const reply = await sendChatQuery(text, [...chatMessages, userMsg], {
        location: selectedLocation,
        analysis: analysisResult,
      });
      addChatMessage(reply);
    } catch (err) {
      setSendError(
        err instanceof Error ? err.message : 'Unable to process your question right now.'
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] min-h-[520px] max-w-4xl flex-col px-4 py-6 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0B1E3B] text-teal-300 shadow-sm">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-display text-lg font-bold text-[#0B1E3B] sm:text-xl">
              AI Assistant
            </h1>
            <p className="text-xs text-slate-500">
              Helpful flood preparedness and environmental data answers
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {selectedLocation ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-medium text-[#0F766E]">
              <MapPin className="h-3.5 w-3.5" />
              {selectedLocation.place_name || selectedLocation.district}
            </span>
          ) : (
            <Link
              to="/assessment"
              className="text-xs font-semibold text-[#0F766E] transition-colors hover:text-[#0B1E3B]"
            >
              Add location context →
            </Link>
          )}

          {chatMessages.length > 0 && (
            <button
              type="button"
              onClick={() => {
                clearChat();
                setSendError(null);
              }}
              className="rn-btn inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 hover:text-[#0B1E3B]"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Conversational Panel */}
      <div className="saas-panel flex flex-1 flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto px-5 py-6 sm:px-8">
          <AnimatePresence mode="wait">
            {chatMessages.length === 0 ? (
              <motion.div
                key="chat-welcome"
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.3, ease: SAAS_EASE }}
                className="flex h-full flex-col items-center justify-center py-6 text-center"
              >
                <div className="rn-float-slow flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-50 text-[#0D9488] shadow-sm">
                  <Bot className="h-6 w-6" />
                </div>
                <h2 className="mt-4 font-display text-2xl font-bold tracking-tight text-[#0B1E3B] sm:text-3xl">
                  Hello! How can I help you?
                </h2>
                <p className="mt-2 max-w-md text-sm text-slate-500">
                  Ask about flood safety steps, nearby monitoring stations, or how to interpret Telangana&apos;s historical records.
                </p>

                <div className="mt-7 grid w-full max-w-xl grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {STARTER_PROMPTS.map((prompt, idx) => (
                    <motion.button
                      key={prompt}
                      type="button"
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.32, delay: 0.08 + idx * 0.05, ease: SAAS_EASE }}
                      onClick={() => void handleSend(prompt)}
                      className="rn-lift-sm rounded-xl border border-slate-200 bg-[#F6F8FB] px-4 py-3 text-left text-xs font-medium text-[#0B1E3B] transition-all hover:border-[#0D9488] hover:bg-white"
                    >
                      {prompt}
                    </motion.button>
                  ))}
                </div>
              </motion.div>
            ) : (
              <motion.div
                key="chat-thread"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.2 }}
                className="space-y-4"
              >
                {chatMessages.map((msg) => {
                  const isUser = msg.role === 'user';
                  return (
                    <motion.div
                      key={msg.id}
                      initial={{ opacity: 0, y: 10, scale: 0.985 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      transition={{ duration: 0.28, ease: SAAS_EASE }}
                      className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
                    >
                      {!isUser && (
                        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-teal-50 text-[#0D9488]">
                          <Bot className="h-4 w-4" />
                        </div>
                      )}

                      <div
                        className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                          isUser
                            ? 'rounded-tr-sm bg-[#0B1E3B] text-white shadow-sm'
                            : 'rounded-tl-sm border border-slate-200 bg-[#F6F8FB] text-[#0F172A]'
                        }`}
                      >
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      </div>

                      {isUser && (
                        <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-[#0B1E3B]">
                          <User className="h-4 w-4" />
                        </div>
                      )}
                    </motion.div>
                  );
                })}

                {sending && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-2.5 text-xs font-medium text-slate-500"
                  >
                    <Loader2 className="h-4 w-4 animate-spin text-[#0D9488]" />
                    <span>Preparing answer...</span>
                  </motion.div>
                )}

                {sendError && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800"
                  >
                    <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                    <span>{sendError}</span>
                  </motion.div>
                )}

                <div ref={endRef} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Message Composer */}
        <div className="border-t border-slate-200/80 bg-[#F6F8FB] px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2 rounded-xl border border-slate-300 bg-white p-1.5 shadow-sm transition focus-within:border-[#0D9488] focus-within:ring-2 focus-within:ring-teal-100">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  void handleSend();
                }
              }}
              placeholder="Ask about rainfall, river levels, or flood safety..."
              aria-label="Ask RescueNet AI"
              className="flex-1 bg-transparent px-3 py-2 text-sm text-[#0F172A] placeholder:text-slate-400 focus:outline-none"
            />
            <button
              type="button"
              disabled={sending || !input.trim()}
              onClick={() => void handleSend()}
              aria-label="Send message"
              className="rn-btn inline-flex h-9 items-center gap-1.5 rounded-lg bg-[#0B1E3B] px-4 text-xs font-semibold text-white hover:bg-[#0F766E] disabled:bg-slate-300"
            >
              <Send className="h-3.5 w-3.5" />
              <span>Send</span>
            </button>
          </div>
          <p className="mt-2 text-center text-[11px] text-slate-500">
            Informational guidance grounded in Telangana monitoring records. For emergencies, call 1077 or 112.
          </p>
        </div>
      </div>
    </div>
  );
};
