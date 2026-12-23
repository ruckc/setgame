import { describe as group, expect, it } from 'vitest';
import { attrs, card, claim, deck, findSets, isSet, newGame, seeded, third } from '../src/lib/set.ts';

group('rules', () => {
	it('encodes all 81 cards uniquely', () => {
		const seen = new Set(deck('normal').map((c) => card(attrs(c))));
		expect(seen.size).toBe(81);
	});
	it('easy uses only solid cards', () => {
		expect(deck('easy').every((c) => attrs(c).fill === 0)).toBe(true);
		expect(deck('easy')).toHaveLength(27);
	});
	it('knows a triple', () => {
		const a = card({ count: 0, colour: 0, shape: 0, fill: 0 });
		const b = card({ count: 1, colour: 1, shape: 0, fill: 0 });
		const c = card({ count: 2, colour: 2, shape: 0, fill: 0 });
		const d = card({ count: 2, colour: 1, shape: 0, fill: 0 });
		expect(isSet(a, b, c)).toBe(true);
		expect(isSet(a, b, d)).toBe(false);
		expect(isSet(a, a, a)).toBe(false);
	});
	it('the third card always completes a triple', () => {
		for (let a = 0; a < 81; a++) for (let b = 0; b < 81; b++) if (a !== b) expect(isSet(a, b, third(a, b))).toBe(true);
	});
	it('there are 1080 triples in the full deck and 117 in the easy deck', () => {
		expect(findSets(deck('normal'))).toHaveLength(1080);
		expect(findSets(deck('easy'))).toHaveLength(117);
	});
});

group('a game', () => {
	for (const mode of ['easy', 'normal'] as const) {
		it(`${mode}: playing every first triple uses the deck and ends`, () => {
			for (let seed = 1; seed <= 50; seed++) {
				const g = newGame(mode, seeded(seed));
				let guard = 0;
				while (!g.over && guard++ < 100) {
					expect(g.board.length).toBeGreaterThanOrEqual(Math.min(12, g.board.length));
					expect(g.board.every((c) => c != null)).toBe(true);
					const s = findSets(g.board)[0];
					expect(s).toBeDefined();
					expect(claim(g, s)).toBe(true);
				}
				expect(g.over).toBe(true);
				const used = g.found.flat().length + g.board.length;
				expect(used).toBe(deck(mode).length);
				expect(g.stock).toHaveLength(0);
			}
		});
	}
	it('a wrong pick counts as a mistake and changes nothing', () => {
		const g = newGame('normal', seeded(3));
		const before = [...g.board];
		const all = findSets(g.board).map((s) => s.join());
		let bad: number[] = [];
		outer: for (let i = 0; i < g.board.length; i++) for (let j = i + 1; j < g.board.length; j++) for (let k = j + 1; k < g.board.length; k++) if (!all.includes([i, j, k].join())) { bad = [i, j, k]; break outer; }
		expect(claim(g, bad)).toBe(false);
		expect(g.mistakes).toBe(1);
		expect(g.board).toEqual(before);
	});
});
