import { defineConfig } from 'vite';

export default defineConfig({
  // Relative Pfade, damit die App sowohl lokal als auch auf GitHub Pages
  // unter jedem beliebigen Repository-Namen funktioniert.
  base: './',
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
  },
});
