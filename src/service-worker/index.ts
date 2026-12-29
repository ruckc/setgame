// Keeps the app on the device, so the installed app opens at once and the games work offline. The app's code, pages
// and icons are saved when a version installs. The photo helper's runtime and models are big (tens of MB), so they
// are saved only once the helper is first used, then kept across versions.
import { immutable, assets, prerendered } from '$app/manifest';
import { version } from '$app/env';
import { self as sw } from '$app/service-worker';

const APP = `triples-${version}`;
const VISION = 'triples-vision-1'; // models change name when they change, so a kept one is never stale
const big = (path: string) => /\.(wasm|onnx)$/.test(path);
const ALL = [...new Set([...immutable, ...assets, ...prerendered].map((e) => '/' + e.path))];
const SHELL = ALL.filter((p) => !big(p) && p !== '/CNAME' && p !== '/.nojekyll');

sw.addEventListener('install', (e) => {
	// No skipWaiting here: the new version waits until the page offers "Reload", so a game is never cut off.
	e.waitUntil(caches.open(APP).then((c) => c.addAll(SHELL)));
});

sw.addEventListener('activate', (e) => {
	e.waitUntil(
		(async () => {
			for (const key of await caches.keys()) if (key !== APP && key !== VISION) await caches.delete(key);
			const vision = await caches.open(VISION);
			const now = new Set(ALL);
			for (const req of await vision.keys()) if (!now.has(new URL(req.url).pathname)) await vision.delete(req);
			await sw.clients.claim();
		})()
	);
});

sw.addEventListener('message', (e) => {
	if ((e.data as { type?: string } | null)?.type === 'skip-waiting') void sw.skipWaiting();
});

sw.addEventListener('fetch', (e) => {
	const url = new URL(e.request.url);
	if (e.request.method !== 'GET' || url.origin !== sw.location.origin) return;
	e.respondWith(answer(e.request, url.pathname));
});

async function answer(req: Request, path: string): Promise<Response> {
	if (big(path)) {
		const c = await caches.open(VISION);
		const hit = await c.match(path);
		if (hit) return hit;
		const res = await fetch(req);
		if (res.ok) await c.put(path, res.clone());
		return res;
	}
	const c = await caches.open(APP);
	// Pages are saved under their clean URL (/play/easy) or as .html; the home page as /.
	const hit = (await c.match(path)) ?? (await c.match(`${path}.html`)) ?? (path.endsWith('/') ? await c.match(`${path}index.html`) : undefined);
	if (hit) return hit;
	try {
		return await fetch(req);
	} catch {
		return (await c.match('/')) ?? (await c.match('/index.html')) ?? Response.error();
	}
}
