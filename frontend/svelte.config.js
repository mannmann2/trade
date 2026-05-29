import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
  preprocess: vitePreprocess(),
  kit: {
    // SPA: prerender the shell, route everything client-side
    adapter: adapter({ fallback: 'index.html' }),
    prerender: { entries: [] }
  }
};

export default config;
