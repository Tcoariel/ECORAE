import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000', '/docs.html': 'http://127.0.0.1:8000' },
  },
  build: {
    outDir: '../app/dist',
    emptyOutDir: false,
    assetsDir: '',
    rollupOptions: {
      output: {
        entryFileNames: 'app.js',
        assetFileNames: 'style[extname]',
        inlineDynamicImports: true,
      },
    },
  },
});
