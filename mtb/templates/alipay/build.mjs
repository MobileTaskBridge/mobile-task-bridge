import { resolve } from 'node:path';
import react from '@vitejs/plugin-react';
import { build } from 'vite';

const root = resolve(process.argv[2]);
await build({
  root, configFile: false, plugins: [react()],
  resolve: { alias: { '@': root } },
  build: { target: 'es2022' },
});
