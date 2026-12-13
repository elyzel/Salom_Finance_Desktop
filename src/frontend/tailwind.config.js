/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        border: 'var(--border)',
        input: 'var(--border)',
        ring: 'var(--focus-ring)',
        background: 'var(--background)',
        foreground: 'var(--text)',
        primary: { DEFAULT: 'var(--primary)', foreground: 'var(--primary-foreground)' },
        'primary-hover': 'var(--primary-hover)',
        secondary: { DEFAULT: 'var(--surface-muted)', foreground: 'var(--text)' },
        muted: { DEFAULT: 'var(--surface-muted)', foreground: 'var(--text-secondary)' },
        accent: { DEFAULT: 'var(--accent-soft)', foreground: 'var(--lime-text)' },
        destructive: { DEFAULT: 'var(--expense)', foreground: 'var(--primary-foreground)' },
        income: 'var(--income)',
        expense: 'var(--expense)',
        warning: 'var(--warning)',
        surface: 'var(--surface)',
      },
      borderRadius: { lg: 'var(--radius)', md: 'calc(var(--radius) - 2px)', sm: 'calc(var(--radius) - 4px)' },
    },
  },
  plugins: [],
}
