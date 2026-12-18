// Same console source (.project/visualization), served on 127.0.0.1:5174 with /host-api proxied to the pinned Inspector.
const V = '/Users/MBP/Exp/CogniGuard/.project/visualization';
const { createServer } = await import(V + '/node_modules/vite/dist/node/index.js');
const react = (await import(V + '/node_modules/@vitejs/plugin-react/dist/index.js')).default;
const server = await createServer({
  configFile: false, root: V, cacheDir: '/private/tmp/cg_console_capture/vite-cache', plugins: [react()],
  server: { host: '127.0.0.1', port: 5174, strictPort: true,
    proxy: { '/host-api': { target: 'http://127.0.0.1:8767', changeOrigin: true, rewrite: (p) => p.replace(/^\/host-api/, '') } } },
});
await server.listen(); console.log('console (alt) on 5174');
