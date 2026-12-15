import React, { useEffect, useRef, useState } from 'react';
import {
  AnimatePresence,
  motion,
  useMotionValue,
  useReducedMotion,
  useSpring,
} from 'framer-motion';

interface ClickRipple {
  id: number;
  x: number;
  y: number;
}

interface RadarCursorProps {
  /** Enables global desktop radar cursor across all pages */
  enabled?: boolean;
}

function supportsFineMousePointer(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return (
    window.matchMedia('(any-pointer: fine)').matches ||
    window.matchMedia('(pointer: fine)').matches
  );
}

export const RadarCursor: React.FC<RadarCursorProps> = ({ enabled = true }) => {
  const shouldReduceMotion = Boolean(useReducedMotion());
  const [eligible, setEligible] = useState(false);
  const [cursorVisible, setCursorVisible] = useState(false);
  const [ripples, setRipples] = useState<ClickRipple[]>([]);
  const isVisibleRef = useRef(false);

  const rawX = useMotionValue(-120);
  const rawY = useMotionValue(-120);
  const dotX = useSpring(rawX, { stiffness: 950, damping: 46, mass: 0.15 });
  const dotY = useSpring(rawY, { stiffness: 950, damping: 46, mass: 0.15 });
  const ringX = useSpring(rawX, { stiffness: 280, damping: 24, mass: 0.32 });
  const ringY = useSpring(rawY, { stiffness: 280, damping: 24, mass: 0.32 });

  useEffect(() => {
    if (!enabled || shouldReduceMotion || !supportsFineMousePointer()) {
      setEligible(false);
      setCursorVisible(false);
      isVisibleRef.current = false;
      document.documentElement.classList.remove('radar-cursor-active');
      return;
    }

    setEligible(true);
    let rippleSeq = 0;

    const setCursorActive = (active: boolean, x?: number, y?: number) => {
      if (active && x !== undefined && y !== undefined) {
        if (!isVisibleRef.current) {
          rawX.jump(x);
          rawY.jump(y);
          dotX.jump(x);
          dotY.jump(y);
          ringX.jump(x);
          ringY.jump(y);
        } else {
          rawX.set(x);
          rawY.set(y);
        }
      }

      if (isVisibleRef.current !== active) {
        isVisibleRef.current = active;
        setCursorVisible(active);
        if (active) {
          document.documentElement.classList.add('radar-cursor-active');
        } else {
          document.documentElement.classList.remove('radar-cursor-active');
        }
      }
    };

    const handlePointerMove = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') {
        setCursorActive(false);
        return;
      }
      setCursorActive(true, e.clientX, e.clientY);
    };

    const handlePointerDown = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') {
        setCursorActive(false);
        return;
      }
      setCursorActive(true, e.clientX, e.clientY);

      rippleSeq += 1;
      const id = rippleSeq;
      const x = e.clientX;
      const y = e.clientY;
      setRipples((prev) => [...prev.slice(-3), { id, x, y }]);
      window.setTimeout(() => {
        setRipples((prev) => prev.filter((r) => r.id !== id));
      }, 460);
    };

    const handleLeave = () => {
      setCursorActive(false);
    };

    window.addEventListener('pointermove', handlePointerMove, { passive: true });
    window.addEventListener('pointerdown', handlePointerDown, { passive: true });
    document.documentElement.addEventListener('mouseleave', handleLeave);

    return () => {
      isVisibleRef.current = false;
      document.documentElement.classList.remove('radar-cursor-active');
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerdown', handlePointerDown);
      document.documentElement.removeEventListener('mouseleave', handleLeave);
    };
  }, [enabled, shouldReduceMotion, rawX, rawY, dotX, dotY, ringX, ringY]);

  if (!eligible || shouldReduceMotion) {
    return null;
  }

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[90] overflow-hidden"
    >
      {/* Click radar ripples */}
      <AnimatePresence>
        {ripples.map((r) => (
          <motion.span
            key={r.id}
            initial={{ opacity: 0.78, scale: 0.5 }}
            animate={{ opacity: 0, scale: 1.9 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
            style={{
              left: r.x,
              top: r.y,
              x: '-50%',
              y: '-50%',
            }}
            className="absolute h-8 w-8 rounded-full border border-[#00D9FF] shadow-[0_0_14px_rgba(0,217,255,0.65)]"
          />
        ))}
      </AnimatePresence>

      {/* Subtle circular radar outer ring */}
      <motion.div
        style={{
          x: ringX,
          y: ringY,
          translateX: '-50%',
          translateY: '-50%',
        }}
        animate={{
          opacity: cursorVisible ? 1 : 0,
          scale: cursorVisible ? 1 : 0.65,
        }}
        transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
        className="absolute left-0 top-0 flex h-8 w-8 items-center justify-center"
      >
        <motion.span
          animate={{ scale: [1, 1.15, 1], opacity: [0.28, 0.55, 0.28] }}
          transition={{ duration: 2.0, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute inset-0 rounded-full bg-[#00D9FF]/20 blur-[4px]"
        />

        <span className="absolute inset-0 rounded-full border border-[#00D9FF]/80 shadow-[0_0_14px_rgba(0,217,255,0.42)]" />
        <span className="absolute inset-[4px] rounded-full border border-dashed border-[#F4FAFF]/30" />

        <motion.span
          animate={{ rotate: 360 }}
          transition={{ duration: 3.6, repeat: Infinity, ease: 'linear' }}
          style={{
            background:
              'conic-gradient(from 0deg, rgba(0,217,255,0.34) 0deg, rgba(0,217,255,0.08) 55deg, transparent 85deg, transparent 360deg)',
          }}
          className="absolute inset-[1px] rounded-full"
        />
      </motion.div>

      {/* Small glowing cyan center pinpoint */}
      <motion.div
        style={{
          x: dotX,
          y: dotY,
          translateX: '-50%',
          translateY: '-50%',
        }}
        animate={{
          opacity: cursorVisible ? 1 : 0,
          scale: cursorVisible ? 1 : 0.5,
        }}
        transition={{ duration: 0.14 }}
        className="absolute left-0 top-0 flex h-2 w-2 items-center justify-center"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-[#F4FAFF] shadow-[0_0_10px_2px_#00D9FF]" />
      </motion.div>
    </div>
  );
};
