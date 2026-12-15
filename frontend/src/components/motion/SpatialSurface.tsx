import React, { useRef } from 'react';
import {
  motion,
  useMotionValue,
  useReducedMotion,
  useSpring,
  type HTMLMotionProps,
} from 'framer-motion';
import {
  getFloatingLoopAnimation,
  reducedMotionFadeVariants,
  scrollFallVariants,
  scrollRiseVariants,
  TILT_SPRING_CONFIG,
} from './spatialMotionPresets';

interface SpatialFloatProps {
  children: React.ReactNode;
  seed?: number;
  amplitude?: number;
  className?: string;
}

/**
 * Wraps UI panels or decorative badges in a slow, zero-gravity vertical + horizontal float.
 * Automatically disables motion when user prefers reduced motion.
 */
export const SpatialFloat: React.FC<SpatialFloatProps> = ({
  children,
  seed = 0,
  amplitude = 5,
  className = '',
}) => {
  const shouldReduceMotion = useReducedMotion();
  const loop = getFloatingLoopAnimation(seed, shouldReduceMotion, amplitude);

  return (
    <motion.div
      animate={loop.animate}
      transition={loop.transition}
      className={className}
    >
      {children}
    </motion.div>
  );
};

interface SpatialCardProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  children: React.ReactNode;
  /** Subtle pointer-reactive 3D tilt intensity in degrees (0 disables tilt) */
  tiltDegrees?: number;
  /** Optional slow idle floating motion index (omit on data/chart cards so readings remain crisp) */
  floatSeed?: number;
  /** Reveal animation mode: 'scroll' rises on enter, 'fall' drops gently from above, 'mount' animates immediately, 'none' skips reveal */
  revealMode?: 'scroll' | 'fall' | 'mount' | 'none';
}

/**
 * Reusable 3D spatial surface with smooth reveal, subtle perspective tilt, and soft cyan depth glow.
 */
export const SpatialCard: React.FC<SpatialCardProps> = ({
  children,
  tiltDegrees = 2,
  floatSeed,
  revealMode = 'scroll',
  className = '',
  style,
  onMouseMove,
  onMouseLeave,
  ...rest
}) => {
  const shouldReduceMotion = useReducedMotion();
  const cardRef = useRef<HTMLDivElement>(null);

  const rawRotateX = useMotionValue(0);
  const rawRotateY = useMotionValue(0);
  const rotateX = useSpring(rawRotateX, TILT_SPRING_CONFIG);
  const rotateY = useSpring(rawRotateY, TILT_SPRING_CONFIG);

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    onMouseMove?.(e);
    if (shouldReduceMotion || tiltDegrees <= 0 || !cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const normX = (e.clientX - rect.left) / rect.width - 0.5;
    const normY = (e.clientY - rect.top) / rect.height - 0.5;
    rawRotateY.set(normX * tiltDegrees * 2);
    rawRotateX.set(-normY * tiltDegrees * 2);
  };

  const handleMouseLeave = (e: React.MouseEvent<HTMLDivElement>) => {
    onMouseLeave?.(e);
    rawRotateX.set(0);
    rawRotateY.set(0);
  };

  const revealProps =
    revealMode === 'scroll'
      ? {
          variants: shouldReduceMotion ? reducedMotionFadeVariants : scrollRiseVariants,
          initial: 'hidden',
          whileInView: 'visible',
          viewport: { once: true, amount: 0.14 },
        }
      : revealMode === 'fall'
        ? {
            variants: shouldReduceMotion ? reducedMotionFadeVariants : scrollFallVariants,
            initial: 'hidden',
            whileInView: 'visible',
            viewport: { once: true, amount: 0.16 },
          }
        : revealMode === 'mount'
          ? {
              variants: shouldReduceMotion ? reducedMotionFadeVariants : scrollRiseVariants,
              initial: 'hidden',
              animate: 'visible',
            }
          : {};

  const content = (
    <motion.div
      ref={cardRef}
      {...revealProps}
      whileHover={shouldReduceMotion ? undefined : { y: -3.5 }}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        transformPerspective: 1100,
        transformStyle: 'preserve-3d',
        rotateX: shouldReduceMotion || tiltDegrees <= 0 ? 0 : rotateX,
        rotateY: shouldReduceMotion || tiltDegrees <= 0 ? 0 : rotateY,
        ...style,
      }}
      className={className}
      {...rest}
    >
      {children}
    </motion.div>
  );

  if (floatSeed !== undefined) {
    return (
      <SpatialFloat seed={floatSeed} amplitude={4.5}>
        {content}
      </SpatialFloat>
    );
  }

  return content;
};
