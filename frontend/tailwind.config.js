/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/**/*.{html,js,svelte,ts}'],
  theme: {
    extend: {
      colors: {
        paper:    'var(--paper)',
        'paper-2':'var(--paper-2)',
        'paper-3':'var(--paper-3)',
        ink:      'var(--ink)',
        'ink-2':  'var(--ink-2)',
        'ink-mute':'var(--ink-mute)',
        accent:   'var(--accent)',
        'accent-soft': 'var(--accent-soft)',
        positive: 'var(--positive)',
        negative: 'var(--negative)',
        warning:  'var(--warning)',
        rule:     'var(--rule)'
      },
      fontFamily: {
        sans:    ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono:    ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
        display: ['"Instrument Serif"', 'ui-serif', 'serif']
      },
      fontSize: {
        '2xs': ['10px', '14px'],
        xs:    ['11px', '15px'],
        sm:    ['12px', '16px'],
        base:  ['13px', '18px'],
        md:    ['14px', '20px'],
        lg:    ['16px', '22px']
      }
    }
  },
  plugins: []
};
