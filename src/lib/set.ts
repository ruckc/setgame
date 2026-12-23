// The rules of the game. A card has four attributes, each 0, 1 or 2; three cards make a triple when, for every
// attribute, they are all the same or all different. That is exactly when each attribute sums to a multiple of 3.

export type Card = number; // 0..80: count + 3 * colour + 9 * shape + 27 * fill
export type Mode = 'easy' | 'normal';

export const COUNT = ['one', 'two', 'three'] as const;
export const COLOUR = ['red', 'green', 'purple'] as const;
export const SHAPE = ['diamond', 'oval', 'wave'] as const;
export const FILL = ['solid', 'striped', 'open'] as const;

export interface Attrs { count: number; colour: number; shape: number; fill: number }

export const attrs = (c: Card): Attrs => ({ count: c % 3, colour: Math.floor(c / 3) % 3, shape: Math.floor(c / 9) % 3, fill: Math.floor(c / 27) });
export const card = (a: Attrs): Card => a.count + 3 * a.colour + 9 * a.shape + 27 * a.fill;

export function describe(c: Card): string {
	const a = attrs(c);
	return `${COUNT[a.count]} ${COLOUR[a.colour]} ${FILL[a.fill]} ${SHAPE[a.shape]}${a.count ? 's' : ''}`;
}

export function isSet(a: Card, b: Card, c: Card): boolean {
	if (a === b || b === c || a === c) return false;
	for (let k = 0, d = 1; k < 4; k++, d *= 3) {
		if ((Math.floor(a / d) % 3 + Math.floor(b / d) % 3 + Math.floor(c / d) % 3) % 3) return false;
	}
	return true;
}

/** The one card that completes a triple with a and b. */
export function third(a: Card, b: Card): Card {
	let out = 0;
	for (let k = 0, d = 1; k < 4; k++, d *= 3) {
		const x = Math.floor(a / d) % 3, y = Math.floor(b / d) % 3;
		out += ((6 - x - y) % 3) * d;
	}
	return out;
}

/** Every triple among the cards, as index triples into `cards`, in order. */
export function findSets(cards: readonly (Card | null)[]): [number, number, number][] {
	const out: [number, number, number][] = [];
	for (let i = 0; i < cards.length; i++) {
		const a = cards[i]; if (a == null) continue;
		for (let j = i + 1; j < cards.length; j++) {
			const b = cards[j]; if (b == null) continue;
			for (let k = j + 1; k < cards.length; k++) {
				const c = cards[k]; if (c != null && isSet(a, b, c)) out.push([i, j, k]);
			}
		}
	}
	return out;
}

/** Easy uses only the 27 solid cards; normal uses all 81. */
export function deck(mode: Mode): Card[] {
	const n = mode === 'easy' ? 27 : 81;
	return Array.from({ length: n }, (_, i) => i);
}

export function shuffle<T>(xs: T[], rand: () => number = Math.random): T[] {
	for (let i = xs.length - 1; i > 0; i--) {
		const j = Math.floor(rand() * (i + 1));
		[xs[i], xs[j]] = [xs[j], xs[i]];
	}
	return xs;
}

/** Seeded random numbers (mulberry32), for repeatable games in tests. */
export function seeded(seed: number): () => number {
	let s = seed >>> 0;
	return () => {
		s = (s + 0x6d2b79f5) >>> 0;
		let t = s;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

export interface Game {
	mode: Mode;
	stock: Card[]; // still to deal, top is the end
	board: (Card | null)[]; // null is an empty slot, filled at the next deal
	found: Card[][];
	mistakes: number;
	hints: number;
	over: boolean;
}

export const START = 12;

export function newGame(mode: Mode, rand: () => number = Math.random): Game {
	const g: Game = { mode, stock: shuffle(deck(mode), rand), board: [], found: [], mistakes: 0, hints: 0, over: false };
	deal(g);
	return g;
}

/**
 * Fill the gaps a triple left (in place, so the other cards don't move) while fewer than twelve are showing; close up
 * any gaps left after that. Then keep adding three while there is no triple and cards remain. The game is over when
 * no triple is left and the stock is empty.
 */
export function deal(g: Game): void {
	for (let i = 0; i < g.board.length; i++) {
		if (g.board[i] == null && live(g) < START && g.stock.length) g.board[i] = g.stock.pop()!;
	}
	g.board = g.board.filter((c) => c != null);
	while (g.board.length < START && g.stock.length) g.board.push(g.stock.pop()!);
	while (findSets(g.board).length === 0 && g.stock.length) {
		for (let n = 0; n < 3 && g.stock.length; n++) g.board.push(g.stock.pop()!);
	}
	g.over = findSets(g.board).length === 0 && g.stock.length === 0;
}

const live = (g: Game) => g.board.filter((c) => c != null).length;

/** Try the three board positions as a triple. Returns whether they were one. */
export function claim(g: Game, picks: number[]): boolean {
	if (g.over || picks.length !== 3 || new Set(picks).size !== 3) return false;
	const cs = picks.map((i) => g.board[i]);
	if (cs.some((c) => c == null) || !isSet(cs[0]!, cs[1]!, cs[2]!)) {
		g.mistakes++;
		return false;
	}
	g.found.push(cs as Card[]);
	for (const i of picks) g.board[i] = null;
	deal(g);
	return true;
}

/** One board position of some triple, more of it for each hint asked on the same board. */
export function hint(g: Game, level: number): number[] {
	const s = findSets(g.board)[0];
	if (!s) return [];
	g.hints++;
	return s.slice(0, Math.min(3, level));
}
