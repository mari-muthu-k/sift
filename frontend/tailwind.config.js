/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Geist', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      colors: {
        page: '#0a0a0b',
        card: '#111114',
        hover: '#16161a',
        'border-base': '#1f1f23',
        'border-raised': '#2a2a30',
        'text-primary': '#ededee',
        'text-muted': '#9a9aa0',
        'text-faint': '#5a5a60',
      },
      keyframes: {
        'fade-in-down': {
          '0%': { opacity: '0', transform: 'translateY(-6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'toast-in': {
          '0%': { opacity: '0', transform: 'translateX(10px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        // 800ms duration earned: new-alert highlight is a celebration, not a transition
        'new-alert': {
          '0%': { borderLeftColor: 'rgb(245 158 11)' },
          '100%': { borderLeftColor: 'transparent' },
        },
        'border-flash': {
          '0%': { opacity: '1' },
          '100%': { opacity: '0' },
        },
        shimmer: {
          '0%': { transform: 'translateX(-120%) skewX(-15deg)' },
          '100%': { transform: 'translateX(400%) skewX(-15deg)' },
        },
        'gentle-pulse': {
          '0%, 100%': { opacity: '0.6' },
          '50%': { opacity: '1' },
        },
      },
      animation: {
        'fade-in-down': 'fade-in-down 0.35s ease-out',
        'toast-in': 'toast-in 0.2s ease-out',
        shimmer: 'shimmer 1.2s ease-in-out forwards',
        'border-flash': 'border-flash 600ms ease-out forwards',
        'gentle-pulse': 'gentle-pulse 2.4s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};
