<script lang="ts">
	import { resolve } from '$app/paths';
	import { Container, Heading, Prose } from '@ruckc/truss-ui';
	import CardFace from '#lib/CardFace.svelte';
	import { card } from '#lib/set.ts';

	const yes = [card({ count: 0, colour: 1, shape: 0, fill: 0 }), card({ count: 1, colour: 1, shape: 1, fill: 0 }), card({ count: 2, colour: 1, shape: 2, fill: 0 })];
	const no = [card({ count: 0, colour: 0, shape: 1, fill: 0 }), card({ count: 1, colour: 0, shape: 1, fill: 0 }), card({ count: 1, colour: 2, shape: 1, fill: 0 })];
</script>

<svelte:head><title>Rules · Triples</title></svelte:head>

<Container size="sm">
	<Prose>
		<Heading level={1}>How to play</Heading>
		<p>Every card has four features, and each feature comes in three kinds:</p>
		<ul>
			<li><strong>Count</strong>: one, two or three symbols</li>
			<li><strong>Colour</strong>: red, green or purple</li>
			<li><strong>Shape</strong>: diamond, oval or wave</li>
			<li><strong>Fill</strong>: solid, striped or open</li>
		</ul>
		<p>Three cards are a <strong>triple</strong> when, for each feature on its own, the three cards are either all the same or all different.</p>

		<h2>A triple</h2>
		<div class="row">{#each yes as c, i (c)}<div class="c"><CardFace card={c} uid="y{i}" /></div>{/each}</div>
		<p>All green, all solid; one, two and three; diamond, oval and wave. Every feature is all the same or all different.</p>

		<h2>Not a triple</h2>
		<div class="row">{#each no as c, i (c)}<div class="c"><CardFace card={c} uid="n{i}" /></div>{/each}</div>
		<p>Two are red and one is purple. Colour is neither all the same nor all different, so it doesn't count.</p>

		<h2>Playing</h2>
		<p>Twelve cards are dealt. Tap three that make a triple; they are replaced from the deck. When no triple is on the table, three more cards are dealt automatically. The game ends when the deck is used up and no triple is left.</p>
		<p>A handy fact: any two cards have exactly one card that completes the triple. Look at two and ask what the third must be.</p>
		<p><strong>Easy</strong> uses only the 27 solid cards, so there are three features to compare. <strong>Normal</strong> uses all 81.</p>
		<p><a href={resolve('/play/[mode]', { mode: 'easy' })}>Start an easy game</a></p>
	</Prose>
</Container>

<style>
	.row { display: flex; gap: 0.75rem; margin: 0.5rem 0; }
	.c { width: 72px; height: 108px; background: var(--card-face); border: 1px solid var(--card-edge); border-radius: 8px; }
	:global(main) { padding-bottom: 5rem; }
</style>
