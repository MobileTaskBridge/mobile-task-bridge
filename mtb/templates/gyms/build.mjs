import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';
import react from '@vitejs/plugin-react';
import { build } from 'vite';

const root = resolve(process.argv[2]);
// These two projects generate index.css as a build step. Use the selected
// app's Tailwind sources, without loading an upstream Vite config or npm hook.
const cli = fileURLToPath(new URL('./node_modules/@tailwindcss/cli/dist/index.mjs', import.meta.url));
execFileSync(process.execPath, [cli, '-i', 'app.css', '-o', 'index.css', '--minify'], {cwd: root});
await build({
  root, configFile: false, envFile: false, plugins: [react()],
  resolve: { alias: { '@': root } },
  build: { target: 'es2022' },
});
