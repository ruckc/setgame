import { describe as group, expect, it } from 'vitest';
import { area, centre, CROP_H, CROP_W, cropCard, decode, homography, percentile, upright, type Quad } from '../src/lib/vision/geometry.ts';
import { triples } from '../src/lib/vision/eyes.ts';

const apply = (m: number[], x: number, y: number) => { const d = m[6] * x + m[7] * y + m[8]; return [(m[0] * x + m[1] * y + m[2]) / d, (m[3] * x + m[4] * y + m[5]) / d]; };

group('geometry', () => {
	it('homography takes the crop corners to the quad', () => {
		const q: Quad = [[10, 20], [70, 25], [80, 120], [5, 110]];
		const m = homography(CROP_W, CROP_H, q);
		[[0, 0], [CROP_W, 0], [CROP_W, CROP_H], [0, CROP_H]].forEach(([x, y], k) => {
			const [u, v] = apply(m, x, y);
			expect(u).toBeCloseTo(q[k][0], 6); expect(v).toBeCloseTo(q[k][1], 6);
		});
	});
	it('upright puts a short edge first and turns clockwise', () => {
		const landscape: Quad = [[0, 0], [150, 0], [150, 100], [0, 100]];
		const u = upright(landscape);
		expect(Math.hypot(u[1][0] - u[0][0], u[1][1] - u[0][1])).toBe(100);
		expect(area(u)).toBeGreaterThan(0);
		const ccw: Quad = [[0, 0], [0, 150], [100, 150], [100, 0]];
		expect(area(upright(ccw))).toBeGreaterThan(0);
	});
	it('decodes a peak and its corners, and merges a neighbour', () => {
		const h = 20, w = 30, plane = h * w;
		const heat = new Float32Array(plane), corners = new Float32Array(8 * plane);
		const q: Quad = [[40, 20], [80, 20], [80, 80], [40, 80]];
		const put = (i: number, j: number, v: number) => {
			heat[i * w + j] = v;
			q.forEach(([x, y], k) => { corners[2 * k * plane + i * w + j] = x - (j + 0.5) * 4; corners[(2 * k + 1) * plane + i * w + j] = y - (i + 0.5) * 4; });
		};
		put(12, 15, 0.9); put(12, 17, 0.6); // a weaker second find of the same card
		const f = decode(heat, corners, h, w, 0.4);
		expect(f).toHaveLength(1);
		expect(f[0].score).toBeCloseTo(0.9);
		expect(centre(f[0].quad)).toEqual([60, 50]);
	});
	it('crops and balances by the paper', () => {
		const W = 100, H = 100, rgba = new Uint8ClampedArray(W * H * 4);
		for (let k = 0; k < W * H; k++) rgba.set([200, 180, 160, 255], k * 4); // warm-lit white paper
		const out = new Float32Array(3 * CROP_W * CROP_H);
		cropCard(rgba, W, H, [[10, 10], [60, 10], [60, 85], [10, 85]], out, 0);
		expect(Math.min(...out)).toBeCloseTo(1, 5);
		expect(Math.max(...out)).toBeCloseTo(1, 5);
	});
	it('percentile matches numpy', () => {
		expect(percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9)).toBeCloseTo(9.1);
	});
	it('finds triples among read cards', () => {
		expect(triples([0, 1, 2, 4])).toEqual([[0, 1, 2]]);
	});
});
