// Serves the console source (with console_fig8.patch applied) on 127.0.0.1:5175, /host-api proxied to inspector_fig8.py.
// Environment: CONSOLE_DIR (console source dir with node_modules), WORK (scratch dir), PORT (Inspector port).
import { resolve } from 'node:path';
const V = resolve(process.env.CONSOLE_DIR);
const P = process.env.PORT || '8768';
const { createServer } = await import(V + '/node_modules/vite/dist/node/index.js');
const react = (await import(V + '/node_modules/@vitejs/plugin-react/dist/index.js')).default;
const server = await createServer({
  configFile: false, root: V, cacheDir: resolve(process.env.WORK, 'vite-cache'), plugins: [react()],
  server: { host: '127.0.0.1', port: 5175, strictPort: true,
    proxy: { '/host-api': { target: `http://127.0.0.1:${P}`, changeOrigin: true, rewrite: (p) => p.replace(/^\/host-api/, '') } } },
});
await server.listen(); console.log('fig8 console on 5175');
