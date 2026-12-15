import React from 'react';

interface FloatingAtmosphereProps {
  /** Ambient lighting variant ('full' | 'subtle' | 'minimal') preserved for caller compatibility */
  variant?: 'full' | 'subtle' | 'minimal';
  /** Optional glow toggle preserved for caller compatibility */
  showEclipseRing?: boolean;
  className?: string;
}

/**
 * Subtle ambient radial highlight helper preserved for component compatibility.
 */
export const BlueVioletEclipseGlow: React.FC<{
  intensity?: 'hero' | 'ambient';
  className?: string;
}> = ({ intensity = 'hero', className = '' }) => {
  const isHero = intensity === 'hero';
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none flex items-center justify-center overflow-hidden ${className}`}
    >
      <div
        className={`rounded-full ${
          isHero
            ? 'h-[520px] w-[520px] sm:h-[680px] sm:w-[680px]'
            : 'h-[400px] w-[400px]'
        }`}
        style={{
          background:
            'radial-gradient(circle at center, rgba(52,127,118,0.025) 0%, rgba(39,127,168,0.02) 48%, transparent 72%)',
        }}
      />
    </div>
  );
};

export const FloatingAtmosphere: React.FC<FloatingAtmosphereProps> = ({
  className = '',
}) => {
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none fixed inset-0 overflow-hidden bg-transparent ${className}`}
    />
  );
};
