import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Bot, MapPin, Send, Trash2, User } from 'lucide-react';
import { FloatingAtmosphere } from '../components/motion/FloatingAtmosphere';
import { SpatialFloat } from '../components/motion/SpatialSurface';
import {
  getButtonLiftProps,
  messageBubbleVariants,
  pageRevealVariants,
} from '../components/motion/spatialMotionPresets';
import { useRescueNet } from '../context/RescueNetContext';
import { sendChatQuery } from '../services/chatService';

export const ChatbotPage: React.FC = () => {
  const { selectedLocation, analysisResult, chatMessages, addChatMessage, clearChat } = useRescueNet();
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const shouldReduceMotion = useReducedMotion();
  const buttonLift = getButtonLiftProps(shouldReduceMotion);

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === 'function') {
      endRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages, sending]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sending) return;

    const userMsg = {
      id: crypto.randomUUID(),
      role: 'user' as const,
      content: text,
      timestamp: new Date().toISOString(),
    };
    addChatMessage(userMsg);
    setInput('');
    setSending(true);

    try {
      const reply = await sendChatQuery(text, [...chatMessages, userMsg], {
        location: selectedLocation,
        analysis: analysisResult,
      });
      addChatMessage(reply);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="relative flex h-full w-full flex-col overflow-hidden bg-[#020308] text-white">
      <FloatingAtmosphere variant="minimal" showEclipseRing />

      {/* Minimal Header */}
      <motion.div
        initial="hidden"
        animate="visible"
        variants={pageRevealVariants}
        className="relative z-10 border-b border-white/15 bg-[#040814]/90 backdrop-blur-md"
      >
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-lg font-bold tracking-wide text-[#F4FAFF] drop-shadow-[0_2px_12px_rgba(0,0,0,0.9)] sm:text-xl">
              Ask RescueNet AI
            </h1>
            {selectedLocation ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-[#060d1f]/90 px-3 py-1 text-xs font-medium text-[#F4FAFF]">
                <MapPin className="h-3.5 w-3.5 text-[#00D9FF]" />
                {selectedLocation.place_name || selectedLocation.district}
              </span>
            ) : (
              <motion.div {...buttonLift}>
                <Link
                  to="/map"
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-[#060d1f]/90 px-3 py-1 text-xs font-medium text-[#F4FAFF] transition hover:border-[#00D9FF]/60 hover:text-[#00D9FF]"
                >
                  <MapPin className="h-3.5 w-3.5 text-[#00D9FF]" />
                  Select location
                </Link>
              </motion.div>
            )}
          </div>

          {chatMessages.length > 0 && (
            <motion.button
              type="button"
              onClick={clearChat}
              {...buttonLift}
              className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-[#060d1f]/90 px-3 py-1.5 text-xs font-semibold text-slate-100 transition hover:border-white/50 hover:text-white"
            >
              <Trash2 className="h-3.5 w-3.5 text-[#00D9FF]" />
              Clear
            </motion.button>
          )}
        </div>
      </motion.div>

      {/* Centered Welcome State or Spacious Conversation Area */}
      {chatMessages.length === 0 && !sending ? (
        <div className="relative z-10 flex flex-1 items-center justify-center px-4 text-center">
          <SpatialFloat seed={1} amplitude={4}>
            <motion.p
              initial="hidden"
              animate="visible"
              variants={pageRevealVariants}
              className="rounded-3xl bg-[#020308]/72 px-7 py-4 text-xl font-bold tracking-wide text-[#F4FAFF] shadow-[0_12px_36px_rgba(0,0,0,0.75)] backdrop-blur-md drop-shadow-[0_2px_16px_rgba(0,0,0,0.95)] sm:text-2xl"
            >
              Hello! How can I help you?
            </motion.p>
          </SpatialFloat>
        </div>
      ) : (
        <div className="relative z-10 flex-1 overflow-y-auto px-4 py-6 sm:px-6 sm:py-8">
          <div className="mx-auto flex max-w-3xl flex-col space-y-6">
            <AnimatePresence initial={false}>
              {chatMessages.map((msg) => {
                const isUser = msg.role === 'user';
                return (
                  <motion.div
                    key={msg.id}
                    variants={messageBubbleVariants}
                    initial="hidden"
                    animate="visible"
                    className={`flex items-start gap-3.5 ${isUser ? 'justify-end' : 'justify-start'}`}
                  >
                    {!isUser && (
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/25 bg-[#060d1f]/90 text-[#00D9FF]">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-3.5 text-sm font-medium leading-relaxed text-[#F4FAFF] shadow-[0_12px_32px_rgba(0,0,0,0.75)] backdrop-blur-xl sm:text-[15px] ${
                        isUser
                          ? 'border border-[#00D9FF]/40 bg-[#081a30]/92'
                          : 'border border-white/20 bg-[#060d1f]/92'
                      }`}
                    >
                      <div className="whitespace-pre-line">{msg.content}</div>
                    </div>

                    {isUser && (
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/25 bg-[#060d1f]/90 text-[#00D9FF]">
                        <User className="h-4 w-4 text-[#00D9FF]" />
                      </div>
                    )}
                  </motion.div>
                );
              })}

              {sending && (
                <motion.div
                  key="sending-indicator"
                  variants={messageBubbleVariants}
                  initial="hidden"
                  animate="visible"
                  className="flex items-start gap-3.5"
                >
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/25 bg-[#060d1f]/90 text-[#00D9FF]">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="rounded-2xl border border-white/20 bg-[#060d1f]/92 px-4 py-3 text-sm font-medium text-slate-100">
                    Thinking...
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <div ref={endRef} />
          </div>
        </div>
      )}

      {/* Message Input Fixed at the Bottom */}
      <div className="relative z-10 border-t border-white/15 bg-[#040814]/92 px-4 py-4 backdrop-blur-md sm:px-6">
        <div className="mx-auto max-w-3xl">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSend();
            }}
            className="flex items-center gap-2.5 rounded-full border border-white/25 bg-[#060d1f]/95 p-2 shadow-[0_14px_38px_rgba(0,0,0,0.75),inset_0_1px_0_rgba(255,255,255,0.08)] transition focus-within:border-[#00D9FF]/75 focus-within:shadow-[0_14px_42px_rgba(0,217,255,0.2)]"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type your message..."
              aria-label="Ask RescueNet AI"
              className="flex-1 bg-transparent px-4 py-2 text-sm font-medium text-[#F4FAFF] placeholder-slate-300 focus:outline-none sm:text-[15px]"
            />
            <motion.button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
              {...buttonLift}
              className="inline-flex items-center gap-1.5 rounded-full bg-white px-5 py-2.5 text-sm font-bold tracking-wide text-[#020308] shadow-[0_0_20px_rgba(255,255,255,0.28)] transition hover:bg-[#F4FAFF] disabled:opacity-45"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">Send</span>
            </motion.button>
          </form>
        </div>
      </div>
    </div>
  );
};
