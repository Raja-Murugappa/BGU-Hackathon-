export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        /* Deep teal: header, links, text accents. */
        deep: { 50: '#edf6f7', 100: '#d2e8eb', 200: '#a9d1d7', 600: '#17616d', 700: '#0f4c57', 800: '#0b3a43', 900: '#072a31' },
        /* Marigold yellow: main buttons, highlights, the active tab. */
        sun: { 50: '#fff9e8', 100: '#fdf0c4', 200: '#fbe28a', 400: '#f6c431', 500: '#e5ad0c', 600: '#b98a05' },
      },
    },
  },
  plugins: [],
}
