import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: { runes: true },
			// Every page is prerendered into build/ and served by GitHub Pages at set.ruck.io.
			adapter: adapter({ pages: 'build', assets: 'build', fallback: '404.html', strict: true }),
			paths: { base: (process.env.BASE_PATH ?? '') as '' | `/${string}` },
			version: { name: process.env.APP_VERSION ?? `dev-${Date.now()}` }
		})
	],
	// truss-ui ships .svelte sources; onnxruntime-web loads its own WebAssembly. Keep both out of pre-bundling.
	optimizeDeps: { exclude: ['@ruckc/truss-ui', 'onnxruntime-web'] },
	worker: { format: 'es' },
	test: { include: ['tests/**/*.test.ts'] }
});
