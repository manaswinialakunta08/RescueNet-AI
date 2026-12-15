import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { SMOOTH_EASE } from './spatialMotionPresets';

interface PageTransitionProps {
  children: React.ReactNode;
  className?: string;
}

/**
 * Smooth floating page transition with gentle fade and vertical movement.
 * Resets transform and filter to 'none' on completion so position: fixed
 * descendants remain anchored to the browser viewport.
 */
export const PageTransition: React.FC<PageTransitionProps> = ({ children, className = '' }) => {
  const shouldReduceMotion = Boolean(useReducedMotion());

  return (
    <motion.div
      initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 16 }}
      animate={
        shouldReduceMotion
          ? { opacity: 1 }
          : {
              opacity: 1,
              y: 0,
              transitionEnd: {
                filter: 'none',
                transform: 'none',
              },
            }
      }
      exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -12 }}
      transition={{
        duration: shouldReduceMotion ? 0.15 : 0.3,
        ease: SMOOTH_EASE,
      }}
      style={{ filter: 'none' }}
      className={className}
    >
      {children}
    </motion.div>
  );
};
