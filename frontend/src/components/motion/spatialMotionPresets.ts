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

/** Slow orbital floating motion for ambient surfaces without bouncing */
export function getFloatingLoopAnimation(seed: number, reducedMotion: boolean | null, amplitude = 5) {
  if (reducedMotion) {
    return {
      animate: { y: 0, x: 0 },
      transition: undefined,
    };
  }
  const direction = seed % 2 === 0 ? 1 : -1;
  const duration = 7.5 + (seed % 4) * 1.1;
  const delay = (seed % 5) * 0.45;
  return {
    animate: {
      y: [-amplitude * 0.55, amplitude * 0.55, -amplitude * 0.55],
      x: [-2 * direction, 2 * direction, -2 * direction],
    },
    transition: {
      duration,
      delay,
      repeat: Infinity,
      ease: 'easeInOut' as const,
    },
  };
}
