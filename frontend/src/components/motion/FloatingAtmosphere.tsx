import React from 'react';
import { motion, useReducedMotion } from 'framer-motion';

interface FloatingAtmosphereProps {
  /** 'full' renders bold blue-violet eclipse + particles; 'subtle' softens ambient lighting; 'minimal' keeps quiet aura */
  variant?: 'full' | 'subtle' | 'minimal';
  /** Displays the large glowing blue-violet circular light ring inspired by the reference design */
  showEclipseRing?: boolean;
  className?: string;
}

const PARTICLES = [
  { id: 'p1', left: '7%', top: '18%', size: 3, dur: 8.5, delay: 0.2, dx: 5, dy: 11 },
  { id: 'p2', left: '15%', top: '72%', size: 3.5, dur: 9.8, delay: 1.1, dx: -6, dy: 12 },
  { id: 'p3', left: '24%', top: '34%', size: 2.5, dur: 9.0, delay: 0.6, dx: 4, dy: 10 },
  { id: 'p4', left: '35%', top: '82%', size: 3, dur: 11.0, delay: 1.8, dx: -5, dy: 13 },
  { id: 'p5', left: '46%', top: '14%', size: 3.5, dur: 9.4, delay: 0.4, dx: 6, dy: 10 },
  { id: 'p6', left: '58%', top: '78%', size: 2.5, dur: 10.2, delay: 1.5, dx: -4, dy: 11 },
  { id: 'p7', left: '68%', top: '26%', size: 3.5, dur: 8.6, delay: 0.9, dx: 5, dy: 12 },
  { id: 'p8', left: '77%', top: '64%', size: 3, dur: 11.4, delay: 0.3, dx: -6, dy: 10 },
  { id: 'p9', left: '86%', top: '22%', size: 3, dur: 9.2, delay: 1.4, dx: 4, dy: 11 },
  { id: 'p10', left: '92%', top: '74%', size: 2.5, dur: 10.0, delay: 0.7, dx: -5, dy: 9 },
  { id: 'p11', left: '12%', top: '48%', size: 2, dur: 8.8, delay: 2.0, dx: 4, dy: 10 },
  { id: 'p12', left: '81%', top: '44%', size: 2.5, dur: 10.4, delay: 1.2, dx: -4, dy: 11 },
];

/**
 * Large glowing blue-violet circular light ring centerpiece (reusable across Hero & ambient views).
 */
export const BlueVioletEclipseGlow: React.FC<{
  intensity?: 'hero' | 'ambient';
  className?: string;
}> = ({ intensity = 'hero', className = '' }) => {
  const shouldReduceMotion = useReducedMotion();
  const isHero = intensity === 'hero';

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none flex items-center justify-center overflow-hidden ${className}`}
    >
      {/* Subtle blue-violet halo ring (opacity-only transition avoids software blur repaint lag) */}
      <motion.div
        className={`relative flex items-center justify-center rounded-full ${
          isHero
            ? 'h-[540px] w-[540px] sm:h-[720px] sm:w-[720px] lg:h-[860px] lg:w-[860px]'
            : 'h-[420px] w-[420px] sm:h-[580px] sm:w-[580px]'
        }`}
        animate={
          shouldReduceMotion
            ? undefined
            : {
                opacity: [0.88, 1, 0.88],
              }
        }
        transition={{ duration: 10, repeat: Infinity, ease: 'easeInOut' }}
      >
        {/* Outer violet-blue bloom */}
        <div
          className="absolute inset-0 rounded-full blur-3xl"
          style={{
            opacity: isHero ? 0.72 : 0.34,
            background:
              'radial-gradient(circle at 50% 45%, rgba(0,0,0,0) 36%, rgba(59,130,246,0.58) 54%, rgba(124,58,237,0.52) 66%, rgba(17,24,39,0) 78%)',
          }}
        />

        {/* Crisp luminous circular halo ring (ice-white core transitioning into electric blue & violet) */}
        <div
          className="absolute inset-[14%] rounded-full"
          style={{
            opacity: isHero ? 0.92 : 0.42,
            border: isHero ? '2px solid rgba(255,255,255,0.65)' : '1px solid rgba(165,180,252,0.45)',
            boxShadow: isHero
              ? '0 0 38px 6px rgba(255,255,255,0.42), 0 0 95px 26px rgba(59,130,246,0.62), 0 0 165px 46px rgba(124,58,237,0.48), inset 0 0 65px 14px rgba(59,130,246,0.42)'
              : '0 0 55px 16px rgba(59,130,246,0.34), 0 0 110px 30px rgba(124,58,237,0.28)',
          }}
        />

        {/* Deep black inner eclipse core so hero text & 3D Telangana map pop with clean contrast */}
        <div
          className="absolute inset-[19%] rounded-full"
          style={{
            background:
              'radial-gradient(circle, rgba(2,3,8,0.92) 48%, rgba(12,18,38,0.45) 86%, rgba(59,130,246,0.08) 100%)',
          }}
        />
      </motion.div>
    </div>
  );
};

export const FloatingAtmosphere: React.FC<FloatingAtmosphereProps> = ({
  variant = 'full',
  showEclipseRing = false,
  className = '',
}) => {
  const shouldReduceMotion = useReducedMotion();
  const particles = variant === 'minimal' ? PARTICLES.slice(0, 7) : PARTICLES;
  const topGlowOpacity = variant === 'full' ? 0.48 : variant === 'subtle' ? 0.34 : 0.24;
  const bottomGlowOpacity = variant === 'full' ? 0.42 : variant === 'subtle' ? 0.28 : 0.2;

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none fixed inset-0 overflow-hidden ${className}`}
    >
      {/* Ultra-subtle black blueprint grid texture matching futuristic space */}
      <div
        className="absolute inset-0 opacity-[0.06]"
        style={{
          backgroundImage:
            'linear-gradient(to right, rgba(255,255,255,0.25) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.25) 1px, transparent 1px)',
          backgroundSize: '84px 84px',
        }}
      />

      {showEclipseRing && (
        <div className="absolute inset-0 flex items-center justify-center">
          <BlueVioletEclipseGlow intensity={variant === 'full' ? 'hero' : 'ambient'} />
        </div>
      )}

      {/* Slow-drifting royal blue ambient upper gradient */}
      <motion.div
        className="absolute -top-44 left-1/2 h-[420px] w-[780px] -translate-x-1/2 rounded-full blur-3xl"
        style={{
          opacity: topGlowOpacity,
          background:
            'radial-gradient(ellipse at center, rgba(59,130,246,0.34) 0%, rgba(124,58,237,0.22) 45%, transparent 72%)',
        }}
        animate={
          shouldReduceMotion
            ? undefined
            : {
                x: ['-52%', '-48%', '-52%'],
                y: [0, 14, 0],
                scale: [1, 1.05, 1],
              }
        }
        transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut' }}
      />

      {/* Slow-drifting deep violet & cyan lower ambient glow */}
      <motion.div
        className="absolute -bottom-48 left-1/2 h-[380px] w-[820px] -translate-x-1/2 rounded-full blur-3xl"
        style={{
          opacity: bottomGlowOpacity,
          background:
            'radial-gradient(ellipse at center, rgba(109,40,217,0.24) 0%, rgba(0,217,255,0.14) 48%, transparent 75%)',
        }}
        animate={
          shouldReduceMotion
            ? undefined
            : {
                x: ['-48%', '-52%', '-48%'],
                y: [0, -12, 0],
                scale: [1.03, 0.98, 1.03],
              }
        }
        transition={{ duration: 22, repeat: Infinity, ease: 'easeInOut' }}
      />

      {/* Subtle floating spatial particles */}
      {particles.map((p, idx) => (
        <motion.span
          key={p.id}
          style={{
            left: p.left,
            top: p.top,
            width: p.size,
            height: p.size,
          }}
          initial={{ opacity: 0.2, y: 0, x: 0 }}
          animate={
            shouldReduceMotion
              ? { opacity: 0.26, y: 0, x: 0 }
              : {
                  y: [-p.dy, p.dy, -p.dy],
                  x: [-p.dx, p.dx, -p.dx],
                  opacity: variant === 'minimal' ? [0.14, 0.42, 0.14] : [0.18, 0.62, 0.18],
                }
          }
          transition={{
            duration: p.dur,
            delay: p.delay,
            repeat: Infinity,
            ease: 'easeInOut',
          }}
          className={`absolute rounded-full ${
            idx % 2 === 0
              ? 'bg-indigo-300 shadow-[0_0_8px_rgba(129,140,248,0.7)]'
              : 'bg-[#00D9FF] shadow-[0_0_8px_rgba(0,217,255,0.65)]'
          }`}
        />
      ))}
    </div>
  );
};
