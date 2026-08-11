/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        teams: {
          purple: '#6264A7',
          'purple-dark': '#464775',
          'purple-light': '#7B83EB',
          bg: '#F5F5F5',
          'bg-dark': '#292929',
          sidebar: '#EBEBEB',
          'sidebar-dark': '#1F1F1F',
          hover: '#E1E1E1',
          'hover-dark': '#3D3D3D',
          border: '#E0E0E0',
          'border-dark': '#404040',
          text: '#242424',
          'text-secondary': '#616161',
          'text-dark': '#FFFFFF',
          success: '#6BB700',
          warning: '#FFAA44',
          danger: '#C4314B',
        },
      },
      fontFamily: {
        'segoe': ['"Segoe UI"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
