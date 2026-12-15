/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#050811',
          900: '#090F1E',
          850: '#0D1529',
          800: '#121D36',
          700: '#1A2948',
        },
        tealaccent: '#14B8A6',
        cyanaccent: '#22D3EE',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        serif: ['Bodoni Moda', 'Georgia', 'Times New Roman', 'serif'],
        display: ['Bodoni Moda', 'Georgia', 'Times New Roman', 'serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
    },
  },
  plugins: [],
};
