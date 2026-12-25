// The page's side of the vision worker: send a photo, get the cards back, and work out the triples among them.
import { asset } from '$app/paths';
import { card, isSet, type Card } from '#lib/set.ts';
import { CARDS, DETECT } from './models.ts';
import type { Read, VisionReply } from './worker.ts';

export interface Seen extends Read {
	card: Card;
	sure: number; // the reader's confidence in the whole card: the product of its four best probabilities
}
export interface Look { cards: Seen[]; triples: [number, number, number][]; backend: string }

export class NotReady extends Error {}

// The models may not be published yet, so the name isn't checked against static/ here; the worker reports a 404.
const url = (name: string) => new URL(asset(`/vision/${name}` as Parameters<typeof asset>[0]), location.href).href;

let worker: Worker | null = null;
let next = 0;
const waiting = new Map<number, (r: VisionReply) => void>();

export async function look(file: Blob): Promise<Look> {
	worker ??= Object.assign(new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' }), {
		onmessage: (e: MessageEvent<VisionReply>) => { waiting.get(e.data.id)?.(e.data); waiting.delete(e.data.id); }
	});
	const image = await createImageBitmap(file, { imageOrientation: 'from-image' });
	const id = next++;
	const reply = await new Promise<VisionReply>((res) => {
		waiting.set(id, res);
		worker!.postMessage({ id, image, models: [url(DETECT), url(CARDS)] }, [image]);
	});
	if (reply.missing) throw new NotReady(reply.error);
	if (reply.error || !reply.cards) throw new Error(reply.error ?? 'No answer from the reader');
	const cards = reply.cards.map((r) => {
		const best = r.probs.map((p) => p.indexOf(Math.max(...p)));
		return { ...r, card: card({ count: best[0], colour: best[1], shape: best[2], fill: best[3] }), sure: r.probs.reduce((s, p) => s * Math.max(...p), 1) };
	});
	// Most certain first: a triple is as certain as its least certain card.
	const weakest = (t: number[]) => Math.min(...t.map((i) => cards[i].sure));
	const found = triples(cards.map((c) => c.card)).sort((a, b) => weakest(b) - weakest(a));
	return { cards, triples: found, backend: reply.backend ?? '' };
}

/** Triples among the cards read, as index triples. Two finds of the same card can't both be in one. */
export function triples(cs: Card[]): [number, number, number][] {
	const out: [number, number, number][] = [];
	for (let i = 0; i < cs.length; i++) for (let j = i + 1; j < cs.length; j++) for (let k = j + 1; k < cs.length; k++) if (isSet(cs[i], cs[j], cs[k])) out.push([i, j, k]);
	return out;
}
