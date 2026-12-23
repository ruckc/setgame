<script lang="ts">
	import { attrs, describe, type Card } from '#lib/set.ts';

	// One card, drawn as SVG. The card is portrait; its symbols lie across it, stacked one above another.
	let { card, uid, landscape = false }: { card: Card; uid: string; landscape?: boolean } = $props();
	const a = $derived(attrs(card));
	const n = $derived(a.count + 1);
	const ys = $derived(Array.from({ length: n }, (_, k) => 75 + (k - (n - 1) / 2) * 32));
	const ink = $derived(`var(--ink-${a.colour})`);
	const fill = $derived(a.fill === 0 ? ink : a.fill === 1 ? `url(#stripe-${uid})` : 'none');

	// Symbols are about 64 wide and 22 tall, centred on 0,0.
	const PATHS = [
		'M-32 0 L0 -12 L32 0 L0 12 Z',
		'M-21 -11 H21 A11 11 0 0 1 21 11 H-21 A11 11 0 0 1 -21 -11 Z',
		'M-30 5 C-34 -6 -24 -13 -14 -10 C-4 -7 4 -4 14 -9 C22 -13 34 -11 31 -2 C28 8 18 13 8 10 C-2 7 -10 4 -20 9 C-26 12 -29 10 -30 5 Z'
	];
</script>

<svg viewBox={landscape ? '0 0 150 100' : '0 0 100 150'} role="img" aria-label={describe(card)}>
	<defs>
		<pattern id="stripe-{uid}" width="3.4" height="4" patternUnits="userSpaceOnUse">
			<rect x="0" y="0" width="1.1" height="4" fill={ink} />
		</pattern>
	</defs>
	<!-- Lying sideways, the same drawing is turned a quarter, so the symbols stand side by side. -->
	<g transform={landscape ? 'translate(75 50) rotate(90) translate(-50 -75)' : undefined}>
		{#each ys as y, k (k)}
			<path d={PATHS[a.shape]} transform="translate(50 {y})" {fill} stroke={ink} stroke-width="2.4" stroke-linejoin="round" />
		{/each}
	</g>
</svg>

<style>
	svg { display: block; width: 100%; height: 100%; }
</style>
