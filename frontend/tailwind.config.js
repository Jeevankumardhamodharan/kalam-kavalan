/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        kk: {
          bg: 'var(--kk-bg)',
          sidebar: 'var(--kk-sidebar)',
          panel: 'var(--kk-panel)',
          panelAlt: 'var(--kk-panel-alt)',
          border: 'var(--kk-border)',
          text: 'var(--kk-text)',
          muted: 'var(--kk-muted)',
          accent: '#2684FF',
          teal: '#14B8A6',
          high: '#EF4444',
          medium: '#F59E0B',
          verified: '#22C55E',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}
