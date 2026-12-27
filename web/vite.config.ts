import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The built page is served by Python, so running the project does not need Node.
  build: { outDir: '../clinical/web', emptyOutDir: true },
  server: { port: 3000, proxy: { '/api': 'http://127.0.0.1:8000' } },
});
