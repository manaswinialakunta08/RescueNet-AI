import React from 'react';
import { motion, useInView, useReducedMotion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';

export const SAAS_EASE = [0.22, 1, 0.36, 1] as const;

interface PageFadeProps {
  children: React.ReactNode;
  routeKey: string;
  className?: string;
}

export const PageFade: React.FC<PageFadeProps> = ({ children, routeKey, className = '' }) => {
  const prefersReduced = useReducedMotion();

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      key={routeKey}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.38, ease: SAAS_EASE }}
      className={`will-change-transform ${className}`}
    >
      {children}
    </motion.div>
  );
};

interface ScrollRevealProps {
  children: React.ReactNode;
  className?: string;
  delay?: number;
  y?: number;
  amount?: number | 'some' | 'all';
}

export const ScrollReveal: React.FC<ScrollRevealProps> = ({
  children,
  className = '',
  delay = 0,
  y = 18,
  amount = 0.08,
}) => {
  const prefersReduced = useReducedMotion();

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount }}
      transition={{ duration: 0.48, delay, ease: SAAS_EASE }}
    >
      {children}
    </motion.div>
  );
};

interface CountUpNumberProps {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
  durationMs?: number;
  className?: string;
  formatLocale?: boolean;
}

function formatNumber(
  num: number,
  decimals: number,
  formatLocale: boolean,
  prefix: string,
  suffix: string
): string {
  const formatted = formatLocale
    ? num.toLocaleString('en-IN', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })
    : num.toFixed(decimals);
  return `${prefix}${formatted}${suffix}`;
}

export const CountUpNumber: React.FC<CountUpNumberProps> = ({
  value,
  decimals = 0,
  suffix = '',
  prefix = '',
  durationMs = 820,
  className = '',
  formatLocale = true,
}) => {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.1 });
  const prefersReduced = useReducedMotion();
  const [displayValue, setDisplayValue] = useState<number>(prefersReduced ? value : 0);

  const finalLabel = formatNumber(value, decimals, formatLocale, prefix, suffix);
  const animatedLabel = formatNumber(displayValue, decimals, formatLocale, prefix, suffix);

  useEffect(() => {
    if (prefersReduced) {
      setDisplayValue(value);
      return;
    }
    if (!inView) return;

    let rafId = 0;
    const startTime = performance.now();

    const step = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / durationMs);
      const eased = 1 - (1 - progress) ** 3;
      setDisplayValue(value * eased);
      if (progress < 1) {
        rafId = window.requestAnimationFrame(step);
      } else {
        setDisplayValue(value);
      }
    };

    rafId = window.requestAnimationFrame(step);
    return () => window.cancelAnimationFrame(rafId);
  }, [value, inView, durationMs, prefersReduced]);

  return (
    <span ref={ref} className={`font-mono tabular-nums tracking-tight ${className}`} aria-label={finalLabel}>
      <span className="sr-only">{finalLabel}</span>
      <span aria-hidden="true">{prefersReduced ? finalLabel : animatedLabel}</span>
    </span>
  );
};

interface AmbientOrbsProps {
  variant?: 'light' | 'dark';
}

export const AmbientOrbs: React.FC<AmbientOrbsProps> = ({ variant = 'light' }) => {
  if (variant === 'dark') {
    return (
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="rn-float-orb-a absolute -right-20 -top-24 h-72 w-72 rounded-full bg-teal-400/15 blur-3xl" />
        <div className="rn-float-orb-b absolute -bottom-28 -left-16 h-64 w-64 rounded-full bg-sky-400/10 blur-3xl" />
      </div>
    );
  }

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      <div className="rn-float-orb-a absolute -top-28 right-[-6%] h-[420px] w-[420px] rounded-full bg-teal-100/65 blur-3xl" />
      <div className="rn-float-orb-b absolute bottom-[-110px] left-[-6%] h-[360px] w-[360px] rounded-full bg-sky-100/55 blur-3xl" />
      <div className="rn-float-soft absolute left-[46%] top-[18%] h-44 w-44 rounded-full bg-teal-50/80 blur-2xl" />
    </div>
  );
};
