<script lang="ts">
	import { resolve } from '$app/paths';
	import { Button, Card, Container, Heading, Stack } from '@ruckc/truss-ui';
	import CardFace from '#lib/CardFace.svelte';
	import { card } from '#lib/set.ts';

	// A triple to show off: everything different.
	const show = [card({ count: 0, colour: 0, shape: 0, fill: 0 }), card({ count: 1, colour: 1, shape: 1, fill: 1 }), card({ count: 2, colour: 2, shape: 2, fill: 2 })];
</script>

<svelte:head><title>Triples: find three that match</title></svelte:head>

<Container size="md">
	<Stack gap={6}>
		<section class="hero">
			<div class="fan" aria-hidden="true">
				{#each show as c, i (c)}<div class="mini" style="--r: {(i - 1) * 8}deg"><CardFace card={c} uid="hero-{i}" /></div>{/each}
			</div>
			<Heading level={1} size="xl">Find three that match</Heading>
			<p>Three cards make a triple when each feature (count, colour, shape and fill) is all the same on the three, or all different.</p>
		</section>

		<div class="grid">
			<Card>
				{#snippet header()}<strong>Easy</strong>{/snippet}
				<p>27 cards, all solid. Three features to compare: a good place to start.</p>
				{#snippet actions()}<Button href={resolve('/play/[mode]', { mode: 'easy' })} icon="play">Play easy</Button>{/snippet}
			</Card>
			<Card>
				{#snippet header()}<strong>Normal</strong>{/snippet}
				<p>The full deck of 81 cards, with solid, striped and open fills.</p>
				{#snippet actions()}<Button href={resolve('/play/[mode]', { mode: 'normal' })} icon="play">Play normal</Button>{/snippet}
			</Card>
			<Card>
				{#snippet header()}<strong>Helper</strong>{/snippet}
				<p>Playing with real cards? Take a photo of the table and your phone shows any triples. Nothing leaves your device.</p>
				{#snippet actions()}<Button href={resolve('/helper')} variant="tonal" icon="image">Open the helper</Button>{/snippet}
			</Card>
		</div>
		<p class="muted">New to it? Read <a href={resolve('/rules')}>the rules</a>.</p>
	</Stack>
</Container>

<style>
	.hero { text-align: center; padding-top: var(--tr-space-6, 2rem); }
	.hero p { max-width: 36rem; margin: 0.5rem auto 0; color: var(--tr-on-surface-variant); }
	.fan { display: flex; justify-content: center; gap: 0.6rem; margin-bottom: 1rem; }
	.mini { width: 64px; height: 96px; background: var(--card-face); border: 1px solid var(--card-edge); border-radius: 8px; transform: rotate(var(--r)); box-shadow: 0 2px 6px rgb(0 0 0 / 0.12); }
	.grid { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); }
	.muted { color: var(--tr-on-surface-variant); text-align: center; padding-bottom: 5rem; }
</style>
