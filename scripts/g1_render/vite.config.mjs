// Builds the offline G1 render page against a checkout of pipecat-kinesics (its web client):
//   KINESICS_WEB=/path/to/pipecat-kinesics/web  $KINESICS_WEB/node_modules/.bin/vite build --config scripts/g1_render/vite.config.mjs
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const web = process.env.KINESICS_WEB;
if (!web) throw new Error('set KINESICS_WEB to the web folder of a pipecat-kinesics checkout');

export default {
  root: here,
  base: './',
  publicDir: false,   // the robot's model files are served from the checkout's public folder at render time
  resolve: { alias: { '@kin': path.join(web, 'src'), '@mujoco/mujoco': path.join(web, 'node_modules', '@mujoco', 'mujoco') } },
  server: { fs: { allow: [here, web] } },
  build: { outDir: path.join(here, 'dist'), emptyOutDir: true, target: 'esnext' },
};
