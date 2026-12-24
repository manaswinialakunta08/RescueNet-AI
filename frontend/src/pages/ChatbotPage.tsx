import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowUpRight,
  Bot,
  Loader2,
  MapPin,
  Send,
  Trash2,
  User,
} from 'lucide-react';
import { SAAS_EASE } from '../components/motion/SaaSMotion';
import { useRescueNet } from '../context/RescueNetContext';
import { sendChatQuery } from '../services/chatService';

const STARTER_PROMPTS = [
  'Is it safe to travel during heavy rain?',
  'Which emergency numbers should I call in Telangana?',
  'Explain the archived rainfall and river data',
  'How should I prepare my household for flooding?',
] as const;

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
    if (chatMessages.length > 0 && typeof endRef.current?.scrollIntoView === 'function') {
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
    <div className="mx-auto flex h-full w-full min-h-0 max-w-5xl flex-1 flex-col overflow-hidden px-4 py-4 sm:px-6 sm:py-5 lg:px-8">
      {/* Compact Top Page Header */}
      <div className="mb-3.5 flex shrink-0 flex-wrap items-center justify-between gap-3 sm:mb-4">
        <div className="flex items-center gap-3.5">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#0B1E3B] text-teal-300 shadow-sm sm:h-12 sm:w-12 sm:rounded-2xl">
            <Bot className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-display text-[1.5rem] font-extrabold leading-tight tracking-[-0.03em] text-[#0B1E3B] sm:text-[1.85rem]">
              AI Assistant
            </h1>
            <p className="text-[14px] text-slate-600 sm:text-[15px]">
              Helpful flood preparedness and environmental data answers
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {selectedLocation ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3.5 py-1.5 text-[13.5px] font-semibold text-[#0F766E]">
              <MapPin className="h-4 w-4 shrink-0" />
              <span className="max-w-[180px] truncate">
                {selectedLocation.place_name || selectedLocation.district}
              </span>
            </span>
          ) : (
            <Link
              to="/assessment"
              className="inline-flex items-center gap-1 rounded-full border border-teal-200/80 bg-teal-50/70 px-3.5 py-1.5 text-[13.5px] font-semibold text-[#0F766E] transition hover:border-[#0D9488] hover:bg-teal-50 hover:text-[#0B1E3B]"
            >
              <span>Add location context</span>
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          )}

          {chatMessages.length > 0 && (
            <button
              type="button"
              onClick={() => {
                clearChat();
                setSendError(null);
              }}
              className="rn-btn inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-[14px] font-semibold text-slate-700 hover:bg-slate-50 hover:text-[#0B1E3B]"
            >
              <Trash2 className="h-4 w-4" />
              <span>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Responsive Chat Workspace (Single Scroll Container Inside) */}
      <section
        aria-label="Chat conversation"
        className="saas-panel flex min-h-0 flex-1 flex-col overflow-hidden"
      >
        {/* Subtle navy-teal top accent bar */}
        <div
          aria-hidden="true"
          className="h-1 shrink-0 bg-gradient-to-r from-[#0B1E3B] via-[#0F766E] to-[#14B8A6]"
        />

        {/* Scrollable Message / Empty-State Region */}
        <div className="flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain px-4 py-5 sm:px-8 sm:py-6">
          <AnimatePresence mode="wait">
            {chatMessages.length === 0 ? (
              <motion.div
                key="chat-welcome"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.28, ease: SAAS_EASE }}
                className="my-auto flex w-full flex-col items-center text-center"
              >
                <div className="rn-float-slow flex h-14 w-14 items-center justify-center rounded-2xl border border-teal-200/80 bg-gradient-to-br from-teal-50 to-white text-[#0D9488] shadow-sm sm:h-16 sm:w-16">
                  <Bot className="h-7 w-7 sm:h-8 sm:w-8" />
                </div>

                <h2 className="mt-4 font-display text-[clamp(1.65rem,3vw,2.45rem)] font-bold leading-tight tracking-[-0.03em] text-[#0B1E3B]">
                  Hello! How can I help you?
                </h2>

                <p className="mt-2 max-w-xl text-[15.5px] leading-relaxed text-slate-600 sm:text-[17px]">
                  Ask about flood safety steps, nearby monitoring stations, or how to interpret
                  Telangana&apos;s historical records.
                </p>

                <div className="mt-6 grid w-full max-w-3xl grid-cols-1 gap-3 sm:mt-7 sm:grid-cols-2 sm:gap-3.5">
                  {STARTER_PROMPTS.map((prompt, idx) => (
                    <motion.button
                      key={prompt}
                      type="button"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.28, delay: 0.05 + idx * 0.04, ease: SAAS_EASE }}
                      onClick={() => void handleSend(prompt)}
                      className="group rn-lift-sm flex items-start justify-between gap-3 rounded-xl border border-slate-200 bg-[#F5F8FC] px-4 py-3.5 text-left text-[14.5px] font-semibold leading-snug text-[#0B1E3B] transition-all hover:border-[#0D9488] hover:bg-white sm:px-5 sm:py-4 sm:text-[15.5px]"
                    >
                      <span>{prompt}</span>
                      <ArrowUpRight className="mt-0.5 h-4 w-4 shrink-0 text-slate-400 transition-all group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-[#0D9488]" />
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
                className="space-y-4 sm:space-y-5"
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
                        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-teal-200/70 bg-teal-50 text-[#0D9488]">
                          <Bot className="h-5 w-5" />
                        </div>
                      )}

                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-3 text-[15.5px] leading-relaxed sm:max-w-[78%] sm:px-5 sm:py-3.5 sm:text-[16.5px] ${
                          isUser
                            ? 'rounded-tr-sm bg-[#0B1E3B] text-white shadow-sm'
                            : 'rounded-tl-sm border border-slate-200/90 bg-[#F5F8FC] text-[#0F172A]'
                        }`}
                      >
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      </div>

                      {isUser && (
                        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-[#0B1E3B]">
                          <User className="h-5 w-5" />
                        </div>
                      )}
                    </motion.div>
                  );
                })}

                {sending && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-2.5 text-[15px] font-medium text-slate-600"
                  >
                    <Loader2 className="h-5 w-5 animate-spin text-[#0D9488]" />
                    <span>Preparing answer...</span>
                  </motion.div>
                )}

                {sendError && (
                  <motion.div
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-[15px] text-rose-800"
                  >
                    <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
                    <span>{sendError}</span>
                  </motion.div>
                )}

                <div ref={endRef} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Fixed Bottom Message Input Area */}
        <div className="shrink-0 border-t border-slate-200/90 bg-[#F5F8FC] px-4 py-3.5 sm:px-7 sm:py-4">
          <div className="flex items-center gap-2.5 rounded-xl border border-slate-300 bg-white p-1.5 shadow-sm transition focus-within:border-[#0D9488] focus-within:ring-2 focus-within:ring-teal-100 sm:p-2">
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
              className="min-w-0 flex-1 bg-transparent px-3 py-2 text-[15.5px] text-[#0F172A] placeholder:text-slate-400 focus:outline-none sm:text-[16.5px]"
            />
            <button
              type="button"
              disabled={sending || !input.trim()}
              onClick={() => void handleSend()}
              aria-label="Send message"
              className="rn-btn inline-flex h-11 shrink-0 items-center gap-2 rounded-xl bg-[#0B1E3B] px-5 text-[15.5px] font-semibold text-white hover:bg-[#0F766E] disabled:bg-slate-300 sm:h-12 sm:px-6 sm:text-[16px]"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </div>
          <p className="mt-2 text-center text-[13.5px] leading-snug text-slate-600 sm:text-[14px]">
            Informational guidance grounded in Telangana monitoring records. For emergencies, call{' '}
            <span className="font-mono font-bold text-[#0B1E3B]">1077</span> or{' '}
            <span className="font-mono font-bold text-[#0B1E3B]">112</span>.
          </p>
        </div>
      </section>
    </div>
  );
};
