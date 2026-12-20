// Vite builds this React app into ../app/static/react, which FastAPI serves at /next (see app/main.py).
// 'base' is the URL prefix the built files are loaded from, so it must match where FastAPI mounts /static.
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  base: '/static/react/',
  build: { outDir: '../app/static/react', emptyOutDir: true },
  // 'npm run dev' (live preview on your own computer): forward /api calls to the Python app running on port 8080
  server: { proxy: { '/api': 'http://127.0.0.1:8080', '/logout': 'http://127.0.0.1:8080' } },
});
