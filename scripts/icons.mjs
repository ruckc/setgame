// Draws the app icons (static/icons/*.png) from static/icons/icon.svg with the browser.
// Run after changing the artwork: NODE_PATH=<playwright's node_modules> node scripts/icons.mjs
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');

const svg = readFileSync('static/icons/icon.svg', 'utf8');
// [file, size, inset]: the maskable icon is the same art (already inside the safe zone); "any" icons get round corners.
const OUT = [
	['static/icons/icon-192.png', 192, 'round'],
	['static/icons/icon-512.png', 512, 'round'],
	['static/icons/maskable-512.png', 512, 'square'],
	['static/icons/apple-touch-icon.png', 180, 'square'],
	['static/icons/favicon-32.png', 32, 'round']
];
const b = await chromium.launch();
const p = await b.newPage();
for (const [file, size, shape] of OUT) {
	await p.setViewportSize({ width: size, height: size });
	const radius = shape === 'round' ? size * 0.22 : 0;
	await p.setContent(`<html><body style="margin:0;background:transparent"><div style="width:${size}px;height:${size}px;border-radius:${radius}px;overflow:hidden">${svg.replace('<svg ', `<svg width="${size}" height="${size}" `)}</div></body></html>`);
	await p.screenshot({ path: file, omitBackground: true });
	console.log(file);
}
await b.close();
