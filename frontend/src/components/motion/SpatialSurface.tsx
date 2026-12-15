import React, { useMemo, useRef } from 'react';
import {
  motion,
  useMotionValue,
  useReducedMotion,
  useSpring,
  type HTMLMotionProps,
} from 'framer-motion';
import {
  getFloatingCssVars,
  reducedMotionFadeVariants,
  scrollFallVariants,
  scrollRiseVariants,
  SMOOTH_EASE,
  TILT_SPRING_CONFIG,
} from './spatialMotionPresets';

interface SpatialFloatProps {
  children: React.ReactNode;
  seed?: number;
  amplitude?: number;
  className?: string;
}

/**
 * Wraps UI panels or cards in a lightweight, GPU-composited continuous vertical float.
 * Automatically disables motion when user prefers reduced motion.
 */
export const SpatialFloat: React.FC<SpatialFloatProps> = ({
  children,
  seed = 0,
  amplitude = 5.5,
  className = '',
}) => {
  const shouldReduceMotion = Boolean(useReducedMotion());
  const floatStyle = useMemo(
    () => getFloatingCssVars(seed, shouldReduceMotion, amplitude),
    [seed, shouldReduceMotion, amplitude]
  );
  const variantIdx = Math.abs(Math.round(seed)) % 5;

  return (
    <div
      style={floatStyle}
      className={`${shouldReduceMotion ? '' : `rn-float-card rn-float-variant-${variantIdx}`} ${className}`.trim()}
    >
      {children}
    </div>
  );
};

interface SpatialCardProps extends Omit<HTMLMotionProps<'div'>, 'children'> {
  children: React.ReactNode;
  /** Subtle pointer-reactive 3D tilt intensity in degrees (0 disables tilt) */
  tiltDegrees?: number;
  /** Optional slow idle floating motion index */
  floatSeed?: number;
  /** Vertical floating travel amplitude in pixels (default: 4) */
  floatAmplitude?: number;
  /** Class applied to the outer SpatialFloat wrapper when floatSeed is provided */
  wrapperClassName?: string;
  /** Reveal animation mode: 'scroll' rises on enter, 'fall' drops gently from above, 'mount' animates immediately, 'none' skips reveal */
  revealMode?: 'scroll' | 'fall' | 'mount' | 'none';
}

/**
 * Reusable 3D spatial surface with smooth reveal, subtle perspective tilt, continuous floating, and hover lift.
 */
export const SpatialCard: React.FC<SpatialCardProps> = ({
  children,
  tiltDegrees = 2,
  floatSeed,
  floatAmplitude = 4,
  wrapperClassName,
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
          viewport: { once: true, amount: 0.06 },
        }
      : revealMode === 'fall'
        ? {
            variants: shouldReduceMotion ? reducedMotionFadeVariants : scrollFallVariants,
            initial: 'hidden',
            whileInView: 'visible',
            viewport: { once: true, amount: 0.06 },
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
      whileHover={
        shouldReduceMotion
          ? undefined
          : { y: -4, transition: { duration: 0.24, ease: SMOOTH_EASE } }
      }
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
    const resolvedWrapperClass =
      wrapperClassName ?? (className.includes('h-full') ? 'h-full' : '');
    return (
      <SpatialFloat seed={floatSeed} amplitude={floatAmplitude} className={resolvedWrapperClass}>
        {content}
      </SpatialFloat>
    );
  }

  return content;
};
