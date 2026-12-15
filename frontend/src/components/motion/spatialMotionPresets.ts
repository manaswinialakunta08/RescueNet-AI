import type { CSSProperties } from 'react';
import type { Transition, Variants } from 'framer-motion';

export const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

export const SPATIAL_SPRING: Transition = {
  type: 'spring',
  stiffness: 170,
  damping: 24,
  mass: 0.85,
};

export const TILT_SPRING_CONFIG = {
  stiffness: 200,
  damping: 22,
  mass: 0.65,
};

/** Smooth fade-and-rise scroll reveal for sections and cards */
export const scrollRiseVariants: Variants = {
  hidden: {
    opacity: 0,
    y: 26,
    scale: 0.985,
  },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: {
      duration: 0.65,
      ease: SMOOTH_EASE,
    },
  },
};

/** Smooth fade-and-fall scroll reveal for homepage information boxes */
export const scrollFallVariants: Variants = {
  hidden: {
    opacity: 0,
    y: -28,
    scale: 0.985,
  },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: {
      duration: 0.68,
      ease: SMOOTH_EASE,
    },
  },
};

/** Fade-only variant used automatically when prefers-reduced-motion is active */
export const reducedMotionFadeVariants: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { duration: 0.25 },
  },
};

/** Directional entrance with subtle downward fall that settles cleanly without bouncing */
export function getDirectionalFallVariants(
  direction: 'left' | 'right' | 'center',
  reducedMotion: boolean | null,
  delay = 0
): Variants {
  if (reducedMotion) {
    return {
      hidden: { opacity: 0 },
      visible: {
        opacity: 1,
        transition: { duration: 0.25, delay: delay * 0.4 },
      },
    };
  }

  const offsetX = direction === 'left' ? -64 : direction === 'right' ? 64 : 0;
  return {
    hidden: {
      opacity: 0,
      x: offsetX,
      y: -22,
      scale: 0.985,
    },
    visible: {
      opacity: 1,
      x: 0,
      y: 0,
      scale: 1,
      transition: {
        duration: 0.72,
        delay,
        ease: SMOOTH_EASE,
      },
    },
  };
}

/** Subtle staggered orchestration across cards, grid columns, or sections */
export const scrollStaggerVariants: Variants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.11,
      delayChildren: 0.04,
    },
  },
};

/** Calm initial entrance for page headers and flagship containers */
export const pageRevealVariants: Variants = {
  hidden: {
    opacity: 0,
    y: 16,
  },
  visible: {
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.55,
      ease: SMOOTH_EASE,
    },
  },
};

/** Smooth bubble entrance for AI Assistant conversation messages */
export const messageBubbleVariants: Variants = {
  hidden: {
    opacity: 0,
    y: 14,
    scale: 0.98,
  },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: {
      duration: 0.38,
      ease: SMOOTH_EASE,
    },
  },
};

/** Subtle lift + gentle tap interaction shared across interactive buttons & links */
export function getButtonLiftProps(reducedMotion: boolean | null) {
  if (reducedMotion) return {};
  return {
    whileHover: { y: -2.5, scale: 1.018 },
    whileTap: { y: 0, scale: 0.985 },
    transition: { type: 'spring' as const, stiffness: 320, damping: 24 },
  };
}

/** Slow vertical floating motion for ambient surfaces without bouncing or shaking */
export function getFloatingLoopAnimation(seed: number, reducedMotion: boolean | null, amplitude = 4.5) {
  if (reducedMotion) {
    return {
      animate: { y: 0 },
      transition: undefined,
    };
  }
  const normalizedSeed = Math.abs(seed);
  const scale = 0.8 + (normalizedSeed % 4) * 0.1;
  const shift = Number((amplitude * scale).toFixed(2));
  const duration = Number((5.8 + (normalizedSeed % 5) * 0.85).toFixed(2));
  const delay = -Number(((normalizedSeed * 1.37) % duration).toFixed(2));
  return {
    animate: {
      y: [0, -shift, 0],
    },
    transition: {
      duration,
      delay,
      repeat: Infinity,
      ease: 'easeInOut' as const,
    },
  };
}

/**
 * Lightweight GPU-composited CSS custom properties for continuous vertical floating.
 * Negative delays ensure elements start floating immediately at varied phases on initial render,
 * refresh, and route navigation.
 */
export function getFloatingCssVars(
  seed: number,
  reducedMotion: boolean | null,
  amplitude = 5.5
): CSSProperties {
  if (reducedMotion) return {};
  const s = Math.abs(seed);
  const effectiveAmp = Math.max(4.5, amplitude);
  const ampVariation = 0.85 + ((s * 3) % 5) * 0.11;
  const yShift = -(effectiveAmp * ampVariation);
  const duration = 4.2 + ((s * 7) % 5) * 0.48;
  const phaseOffset = -(((s * 1.43) % (duration - 0.4)) + 0.25);

  return {
    ['--rn-float-y' as string]: `${yShift.toFixed(2)}px`,
    ['--rn-float-dur' as string]: `${duration.toFixed(2)}s`,
    ['--rn-float-delay' as string]: `${phaseOffset.toFixed(2)}s`,
  };
}
