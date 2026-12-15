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
    <div className="relative flex h-full w-full flex-col overflow-hidden bg-white text-[#202020]">
      <FloatingAtmosphere variant="minimal" />

      {/* Minimal Claude-Style Header */}
      <motion.div
        initial="hidden"
        animate="visible"
        variants={pageRevealVariants}
        className="relative z-10 border-b border-[#E8E9E6] bg-white/95 backdrop-blur-sm"
      >
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-serif text-lg font-bold leading-[1.12] tracking-[-0.025em] text-[#202020] sm:text-xl">
              Ask RescueNet AI
            </h1>
            {selectedLocation ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#DCEFEB] bg-[#DCEFEB]/75 px-3 py-1 text-xs font-semibold text-[#347F76]">
                <MapPin className="h-3.5 w-3.5 text-[#347F76]" />
                {selectedLocation.place_name || selectedLocation.district}
              </span>
            ) : (
              <motion.div {...buttonLift}>
                <Link
                  to="/map"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#E8E9E6] bg-[#F7F7F5] px-3 py-1 text-xs font-semibold text-[#454545] transition hover:border-[#347F76]/40 hover:bg-[#DCEFEB]/40 hover:text-[#202020]"
                >
                  <MapPin className="h-3.5 w-3.5 text-[#347F76]" />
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
              className="inline-flex items-center gap-1.5 rounded-full border border-[#E8E9E6] bg-[#F7F7F5] px-3 py-1.5 text-xs font-semibold text-[#454545] transition hover:bg-[#E8E9E6]/60 hover:text-[#202020]"
            >
              <Trash2 className="h-3.5 w-3.5 text-[#555555]" />
              Clear
            </motion.button>
          )}
        </div>
      </motion.div>

      {/* Centered Welcome State or Spacious Conversation Area */}
      {chatMessages.length === 0 && !sending ? (
        <div className="relative z-10 flex flex-1 items-center justify-center px-4 text-center">
          <SpatialFloat seed={1} amplitude={3.5}>
            <motion.p
              initial="hidden"
              animate="visible"
              variants={pageRevealVariants}
              className="rounded-2xl border border-[#E8E9E6] bg-[#F7F7F5] px-7 py-4 text-xl font-semibold tracking-tight text-[#202020] shadow-sm sm:text-2xl"
            >
              Hello! How can I help you?
            </motion.p>
          </SpatialFloat>
        </div>
      ) : (
        <div className="relative z-10 flex-1 overflow-y-auto px-4 py-6 sm:px-6 sm:py-8">
          <div className="mx-auto flex max-w-3xl flex-col space-y-6">
            <AnimatePresence initial={false}>
              {chatMessages.map((msg, idx) => {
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
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#DCEFEB] bg-[#DCEFEB]/70 text-[#347F76]">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <SpatialFloat seed={idx + 2} amplitude={2}>
                      <div
                        className={`text-sm leading-relaxed text-[#202020] transition-transform duration-200 hover:-translate-y-0.5 sm:text-[15px] ${
                          isUser
                            ? 'max-w-xl rounded-2xl border border-[#E8E9E6] bg-[#F7F7F5] px-4 py-3 font-medium text-[#202020]'
                            : 'max-w-2xl py-1 font-medium text-[#202020]'
                        }`}
                      >
                        <div className="whitespace-pre-line">{msg.content}</div>
                      </div>
                    </SpatialFloat>

                    {isUser && (
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#E8E9E6] bg-[#F7F7F5] text-[#454545]">
                        <User className="h-4 w-4" />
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
                  <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#DCEFEB] bg-[#DCEFEB]/70 text-[#347F76]">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div className="py-1 text-sm font-medium text-[#555555]">
                    Thinking...
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <div ref={endRef} />
          </div>
        </div>
      )}

      {/* Elegant Rounded Input Composer */}
      <div className="relative z-10 border-t border-[#E8E9E6] bg-white/95 px-4 py-4 sm:px-6">
        <div className="mx-auto max-w-3xl">
          <SpatialFloat seed={3} amplitude={2}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="flex items-center gap-2 rounded-2xl border border-[#E8E9E6] bg-white p-2 shadow-[0_2px_10px_rgba(32,32,32,0.03)] transition hover:-translate-y-0.5 focus-within:border-[#347F76]/60 focus-within:shadow-[0_4px_14px_rgba(32,32,32,0.06)]"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Type your message..."
                aria-label="Ask RescueNet AI"
                className="flex-1 bg-transparent px-3.5 py-2 text-sm font-medium text-[#202020] placeholder-[#686868] focus:outline-none sm:text-[15px]"
              />
              <motion.button
                type="submit"
                disabled={!input.trim() || sending}
                aria-label="Send message"
                {...buttonLift}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-[#347F76] px-4 text-xs font-semibold text-white transition hover:bg-[#2B6B63] disabled:bg-[#E8E9E6] disabled:text-[#777777]"
              >
                <Send className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Send</span>
              </motion.button>
            </form>
          </SpatialFloat>
        </div>
      </div>
    </div>
  );
};
