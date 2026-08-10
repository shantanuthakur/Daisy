import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const frontendPort = parseInt(env.VITE_PORT || env.PORT || '5173', 10);
  const backendPort = parseInt(env.VITE_BACKEND_PORT || env.BACKEND_PORT || '8000', 10);
  const backendHost = env.BACKEND_HOST || 'localhost';

  return {
    server: {
      port: frontendPort,
      proxy: {
        '/api': `http://${backendHost}:${backendPort}`,
        '/ws': {
          target: `ws://${backendHost}:${backendPort}`,
          ws: true,
        },
      },
    },
  };
});
