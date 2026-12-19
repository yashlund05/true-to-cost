/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Vantage Bank Deep Midnight Royal Navy scale
        navy: {
          950: '#0B1B36',
          900: '#102447',
          850: '#152E58',
          800: '#1C396B',
          700: '#2B4C84',
          600: '#3E629E',
        },
        // Champagne Gold accent (kept under "teal" token key so every component updates cohesively)
        teal: {
          50: '#FAF6EC',
          100: '#F2E8CF',
          200: '#E5D1A1',
          300: '#D6B672',
          400: '#C8A45D',
          500: '#B89146',
          600: '#9E7932',
          700: '#806024',
          800: '#634A1B',
          900: '#493613',
        },
        // Crisp Cool White & Soft Ice-Gray Canvas
        surface: {
          canvas: '#F4F6FA',
          card: '#FFFFFF',
          subtle: '#F8F9FC',
          muted: '#EEF1F6',
          inset: '#E6EAF2',
        },
        line: {
          DEFAULT: '#E2E7F0',
          strong: '#CBD3E1',
        },
        slate: {
          50: '#F8FAFC',
          100: '#F1F5F9',
          200: '#E2E8F0',
          300: '#CBD5E1',
          400: '#94A3B8',
          500: '#64748B',
          600: '#475569',
          700: '#334155',
          800: '#1E293B',
          900: '#0F172A',
          950: '#0B1B36',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        serif: ['Playfair Display', 'Georgia', 'Times New Roman', 'serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        card: '0 2px 8px -2px rgba(11, 27, 54, 0.05), 0 1px 2px 0 rgba(11, 27, 54, 0.03)',
        'card-hover': '0 10px 24px -6px rgba(11, 27, 54, 0.10), 0 2px 6px -1px rgba(11, 27, 54, 0.04)',
        elevated: '0 16px 40px -10px rgba(11, 27, 54, 0.18), 0 4px 12px -2px rgba(11, 27, 54, 0.06)',
        gold: '0 6px 18px -4px rgba(200, 164, 93, 0.42)',
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
      },
      animation: {
        shimmer: 'shimmer 1.8s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};
