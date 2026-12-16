import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      fontFamily: {
        serif: ['var(--font-newsreader)', 'Georgia', 'serif'],
        sans: ['var(--font-sans)', 'system-ui', 'sans-serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'monospace'],
      },
      colors: {
        paper: '#FAF9F6',
        ink: '#0F172A',
        slateMuted: '#475569',
        hairline: '#E2E8F0',
        navy: '#1E3A5F',
        emeraldVerified: '#0F766E',
        amberWarn: '#B45309',
        crimsonAlert: '#B91C1C',
      },
    },
  },
  plugins: [],
};

export default config;
