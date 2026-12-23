// Pure geometry for the photo helper, shared by the worker and the tests. It decodes the detector's output into card
// outlines, cuts each card out upright, and balances its colour by its paper: the same steps as vision/synth.py and
// vision/train_*.py, so the models see what they were trained on.

export type Pt = [number, number];
export type Quad = [Pt, Pt, Pt, Pt]; // TL, TR, BR, BL of the upright (portrait) card

export const STRIDE = 4;
export const CROP_W = 64;
export const CROP_H = 96;

export interface Found { quad: Quad; score: number }

/**
 * Card outlines from the detector: peaks of `heat` (a 3x3 local maximum above `threshold`), each with its four
 * corners, which are stored relative to the centre of the peak's cell. Overlapping finds are merged, keeping the
 * strongest.
 */
export function decode(heat: Float32Array, corners: Float32Array, h: number, w: number, threshold = 0.4): Found[] {
	const out: Found[] = [];
	const plane = h * w;
	for (let i = 0; i < h; i++) {
		for (let j = 0; j < w; j++) {
			const v = heat[i * w + j];
			if (v < threshold) continue;
			let peak = true;
			for (let di = -1; di <= 1 && peak; di++) {
				for (let dj = -1; dj <= 1; dj++) {
					const y = i + di, x = j + dj;
					if ((di || dj) && y >= 0 && y < h && x >= 0 && x < w && heat[y * w + x] > v) { peak = false; break; }
				}
			}
			if (!peak) continue;
			const cx = (j + 0.5) * STRIDE, cy = (i + 0.5) * STRIDE;
			const q = [0, 1, 2, 3].map((k) => [cx + corners[(2 * k) * plane + i * w + j], cy + corners[(2 * k + 1) * plane + i * w + j]] as Pt) as Quad;
			out.push({ quad: upright(q), score: v });
		}
	}
	out.sort((a, b) => b.score - a.score);
	const kept: Found[] = [];
	for (const f of out) {
		const c = centre(f.quad), r = size(f.quad) * 0.45;
		if (!kept.some((k) => Math.hypot(...sub(centre(k.quad), c)) < r)) kept.push(f);
	}
	return kept;
}

const sub = (a: Pt, b: Pt): Pt => [a[0] - b[0], a[1] - b[1]];
const len = (a: Pt, b: Pt) => Math.hypot(a[0] - b[0], a[1] - b[1]);
export const centre = (q: Quad): Pt => [(q[0][0] + q[1][0] + q[2][0] + q[3][0]) / 4, (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4];
export const area = (q: Quad) => 0.5 * q.reduce((s, p, k) => { const n = q[(k + 1) % 4]; return s + p[0] * n[1] - n[0] * p[1]; }, 0);
export const size = (q: Quad) => Math.sqrt(Math.abs(area(q)));

/** Puts the corners clockwise (on screen) with a short edge first, as the reader expects a portrait card. */
export function upright(q: Quad): Quad {
	let r = [...q] as Quad;
	if (area(r) < 0) r = [r[0], r[3], r[2], r[1]];
	if (len(r[0], r[1]) + len(r[2], r[3]) > len(r[1], r[2]) + len(r[3], r[0])) r = [r[3], r[0], r[1], r[2]];
	return r;
}

/** The 3x3 homography taking (0,0), (W,0), (W,H), (0,H) to the quad's corners, row-major. */
export function homography(W: number, H: number, q: Quad): number[] {
	const src: Pt[] = [[0, 0], [W, 0], [W, H], [0, H]];
	const A: number[][] = [];
	for (let k = 0; k < 4; k++) {
		const [x, y] = src[k], [u, v] = q[k];
		A.push([x, y, 1, 0, 0, 0, -u * x, -u * y, u]);
		A.push([0, 0, 0, x, y, 1, -v * x, -v * y, v]);
	}
	// Gaussian elimination with partial pivoting on the 8x9 augmented matrix.
	for (let c = 0; c < 8; c++) {
		let p = c;
		for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
		[A[c], A[p]] = [A[p], A[c]];
		for (let r = 0; r < 8; r++) {
			if (r === c) continue;
			const f = A[r][c] / A[c][c];
			for (let k = c; k < 9; k++) A[r][k] -= f * A[c][k];
		}
	}
	return [...A.map((row, i) => row[8] / row[i]), 1];
}

/**
 * Cuts the card out upright into CROP_W x CROP_H, sampling the RGBA image bilinearly, and writes it into `out` as
 * planar RGB (3 x CROP_H x CROP_W) at `offset`, each channel divided by its 90th percentile so the paper is about 1.
 */
export function cropCard(rgba: Uint8ClampedArray, W: number, H: number, q: Quad, out: Float32Array, offset: number): void {
	const m = homography(CROP_W, CROP_H, q);
	const n = CROP_W * CROP_H;
	for (let y = 0; y < CROP_H; y++) {
		for (let x = 0; x < CROP_W; x++) {
			const d = m[6] * x + m[7] * y + m[8];
			const sx = Math.min(W - 1, Math.max(0, (m[0] * x + m[1] * y + m[2]) / d));
			const sy = Math.min(H - 1, Math.max(0, (m[3] * x + m[4] * y + m[5]) / d));
			const x0 = Math.floor(sx), y0 = Math.floor(sy), x1 = Math.min(W - 1, x0 + 1), y1 = Math.min(H - 1, y0 + 1);
			const fx = sx - x0, fy = sy - y0;
			for (let c = 0; c < 3; c++) {
				const a = rgba[(y0 * W + x0) * 4 + c], b = rgba[(y0 * W + x1) * 4 + c];
				const e = rgba[(y1 * W + x0) * 4 + c], f = rgba[(y1 * W + x1) * 4 + c];
				out[offset + c * n + y * CROP_W + x] = (a * (1 - fx) + b * fx) * (1 - fy) + (e * (1 - fx) + f * fx) * fy;
			}
		}
	}
	for (let c = 0; c < 3; c++) {
		const ch = out.subarray(offset + c * n, offset + (c + 1) * n);
		const ref = Math.max(20, percentile(ch, 0.9));
		for (let k = 0; k < n; k++) ch[k] = Math.min(1.2, ch[k] / ref);
	}
}

/** numpy's default (linear) percentile. */
export function percentile(v: ArrayLike<number>, p: number): number {
	const s = Float32Array.from(v).sort();
	const at = p * (s.length - 1), lo = Math.floor(at), hi = Math.min(s.length - 1, lo + 1);
	return s[lo] + (s[hi] - s[lo]) * (at - lo);
}
