// Finds and reads the cards in a photo, off the main thread and on the device: the detector outlines every card, then
// the reader names each one's count, colour, shape and fill. ONNX Runtime runs both on the GPU through WebGPU where the
// browser has it, and on the CPU through WebAssembly otherwise. Nothing is sent anywhere.
import * as ort from 'onnxruntime-web/webgpu';
import wasm from 'onnxruntime-web/ort-wasm-simd-threaded.asyncify.wasm?url';
import glue from 'onnxruntime-web/ort-wasm-simd-threaded.asyncify.mjs?url';
import { CROP_H, CROP_W, cropCard, decode, type Quad } from './geometry.ts';

export interface Read {
	quad: Quad; // in the photo's own pixels
	found: number; // how sure the detector is that this is a card
	probs: [number[], number[], number[], number[]]; // count, colour, shape, fill
}
export type VisionRequest = { id: number; image: ImageBitmap; models: [detector: string, reader: string] };
export type VisionReply = { id: number; cards?: Read[]; backend?: string; error?: string; missing?: boolean };

// Without cross-origin isolation (GitHub Pages can't send the headers) there is no shared memory, so one thread.
ort.env.wasm.numThreads = 1;
ort.env.wasm.wasmPaths = { wasm, mjs: glue };

const SIDE = 640; // the detector's input: the photo's longest side

class Missing extends Error {}

let loading: Promise<{ det: ort.InferenceSession; read: ort.InferenceSession; backend: string }> | null = null;
function load([detURL, readURL]: [string, string]) {
	loading ??= (async () => {
		const fetchModel = async (url: string) => {
			const res = await fetch(url);
			if (!res.ok) throw new Missing(`${url}: ${res.status}`);
			return new Uint8Array(await res.arrayBuffer());
		};
		const [d, r] = await Promise.all([fetchModel(detURL), fetchModel(readURL)]);
		const tries: string[][] = 'gpu' in navigator ? [['webgpu'], ['wasm']] : [['wasm']];
		let last: unknown;
		for (const eps of tries) {
			try {
				const opts: ort.InferenceSession.SessionOptions = { executionProviders: eps, graphOptimizationLevel: 'all' };
				const det = await ort.InferenceSession.create(d, opts);
				const read = await ort.InferenceSession.create(r, opts);
				return { det, read, backend: eps[0] === 'webgpu' ? 'WebGPU' : 'WebAssembly' };
			} catch (e) {
				last = e;
			}
		}
		throw last;
	})().catch((e) => { loading = null; throw e; });
	return loading;
}

function pixels(image: ImageBitmap) {
	const s = Math.min(1, SIDE / Math.max(image.width, image.height));
	const w = Math.round(image.width * s), h = Math.round(image.height * s);
	const W = Math.ceil(w / 32) * 32, H = Math.ceil(h / 32) * 32;
	const c = new OffscreenCanvas(W, H).getContext('2d', { willReadFrequently: true })!;
	c.fillStyle = '#808080';
	c.fillRect(0, 0, W, H);
	c.drawImage(image, 0, 0, w, h);
	return { data: c.getImageData(0, 0, W, H).data, W, H, s };
}

async function read(image: ImageBitmap, models: [string, string]): Promise<{ cards: Read[]; backend: string }> {
	const { det, read: reader, backend } = await load(models);
	const { data, W, H, s } = pixels(image);
	const n = W * H;
	const input = new Float32Array(3 * n);
	for (let k = 0; k < n; k++) {
		input[k] = data[k * 4] / 255;
		input[n + k] = data[k * 4 + 1] / 255;
		input[2 * n + k] = data[k * 4 + 2] / 255;
	}
	const out = await det.run({ image: new ort.Tensor('float32', input, [1, 3, H, W]) });
	const heat = out.heat.data as Float32Array, corners = out.corners.data as Float32Array;
	const found = decode(heat, corners, H / 4, W / 4);
	if (!found.length) return { cards: [], backend };

	const per = 3 * CROP_W * CROP_H;
	const batch = new Float32Array(found.length * per);
	found.forEach((f, i) => cropCard(data, W, H, f.quad, batch, i * per));
	const r = await reader.run({ crop: new ort.Tensor('float32', batch, [found.length, 3, CROP_H, CROP_W]) });
	const heads = ['count', 'colour', 'shape', 'fill'].map((k) => r[k].data as Float32Array);
	const cards = found.map((f, i) => ({
		quad: f.quad.map(([x, y]) => [x / s, y / s]) as Quad,
		found: f.score,
		probs: heads.map((h) => Array.from(h.subarray(i * 3, i * 3 + 3))) as Read['probs']
	}));
	return { cards, backend };
}

self.onmessage = async (e: MessageEvent<VisionRequest>) => {
	const { id, image, models } = e.data;
	try {
		const { cards, backend } = await read(image, models);
		self.postMessage({ id, cards, backend } satisfies VisionReply);
	} catch (err) {
		self.postMessage({ id, error: err instanceof Error ? err.message : String(err), missing: err instanceof Missing } satisfies VisionReply);
	} finally {
		image.close();
	}
};
