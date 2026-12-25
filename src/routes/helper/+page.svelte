<script lang="ts">
	import { Badge, Button, Callout, Container, Heading, Spinner, Switch } from '@ruckc/truss-ui';
	import CardFace from '#lib/CardFace.svelte';
	import { describe } from '#lib/set.ts';
	import { look, NotReady, type Look } from '#lib/vision/eyes.ts';

	// Playing with a real deck: photograph the table, and the device finds the cards, reads them and shows any triples.
	const COLOURS = ['#2f6fdb', '#e0a100', '#d43f9a', '#13a3a3', '#7b5cd6', '#e5632a'];
	// A card read with less confidence than this is marked, and a triple that needs it is only a maybe.
	const SURE = 0.8;

	let input: HTMLInputElement;
	let photo = $state<string | null>(null);
	let size = $state({ w: 1, h: 1 });
	let busy = $state(false);
	let result = $state<Look | null>(null);
	let problem = $state<string | null>(null);
	let notReady = $state(false);
	let showAll = $state(false);
	let chosen = $state<number | null>(null);

	async function pick(e: Event) {
		const file = (e.currentTarget as HTMLInputElement).files?.[0];
		if (!file) return;
		if (photo) URL.revokeObjectURL(photo);
		photo = URL.createObjectURL(file);
		result = null; problem = null; notReady = false; chosen = null; busy = true;
		try {
			const bmp = await createImageBitmap(file, { imageOrientation: 'from-image' });
			size = { w: bmp.width, h: bmp.height };
			bmp.close();
			result = await look(file);
		} catch (err) {
			notReady = err instanceof NotReady;
			problem = err instanceof Error ? err.message : String(err);
		} finally {
			busy = false;
			input.value = '';
		}
	}

	const shown = $derived(result ? (chosen == null ? result.triples : [result.triples[chosen]]) : []);
	const colourOf = (card: number) => {
		const k = shown.findIndex((t) => t.includes(card));
		return k < 0 ? null : COLOURS[(chosen ?? k) % COLOURS.length];
	};
	const sureCount = $derived(result ? result.triples.filter((t) => t.every((i) => result!.cards[i].sure >= SURE)).length : 0);
	const unsure = $derived(result ? result.cards.filter((c) => c.sure < SURE).length : 0);
	const pts = (q: [number, number][]) => q.map((p) => p.join(',')).join(' ');
</script>

<svelte:head><title>Helper · Triples</title></svelte:head>

<Container size="md">
	<div class="page">
		<div class="title"><Heading level={1}>Helper</Heading><Badge>Beta</Badge></div>
		<p class="muted">Take a photo of the cards on the table, from above if you can. Your device finds the cards and checks for triples. The photo never leaves it.</p>

		<input bind:this={input} type="file" accept="image/*" capture="environment" onchange={pick} hidden />
		<div class="actions">
			<Button icon="image" size="lg" onclick={() => input.click()} loading={busy}>{photo ? 'Take another photo' : 'Take a photo'}</Button>
			{#if result && result.cards.length}<Switch bind:checked={showAll} label="Show what each card was read as" />{/if}
		</div>

		{#if notReady}
			<Callout intent="warning" title="The card reader isn't ready yet">The helper's models are still being trained and haven't been published. Check back soon; the games work in the meantime.</Callout>
		{:else if problem}
			<Callout intent="danger" title="Couldn't read the photo">{problem}</Callout>
		{/if}

		{#if result}
			<div class="verdict" role="status">
				{#if !result.cards.length}
					<strong>No cards found.</strong> Try again closer, with the whole table in the frame and less glare.
				{:else if sureCount}
					<strong>{sureCount === 1 ? 'There is a triple.' : `There are ${sureCount} triples.`}</strong>{#if result.triples.length > sureCount}<span class="muted"> And {result.triples.length - sureCount} maybe.</span>{/if}
					<span class="muted">{result.cards.length} cards read{unsure ? `, ${unsure} uncertain` : ''}.</span>
				{:else if result.triples.length}
					<strong>Maybe {result.triples.length === 1 ? 'a triple' : `${result.triples.length} triples`}.</strong> <span class="muted">Some of the cards in it weren't read for certain: check the ones outlined in red.</span>
					<span class="muted">{result.cards.length} cards read{unsure ? `, ${unsure} uncertain` : ''}.</span>
				{:else}
					<strong>No triple here.</strong> <span class="muted">Deal three more. ({result.cards.length} cards read{unsure ? `, ${unsure} uncertain, so check those` : ''}.)</span>
				{/if}
			</div>
		{/if}

		{#if photo}
			<div class="photo">
				<img src={photo} alt="The cards on the table" />
				{#if result}
					<svg viewBox="0 0 {size.w} {size.h}" preserveAspectRatio="none" aria-hidden="true">
						{#each result.cards as c, i (i)}
							<polygon points={pts(c.quad)} fill={colourOf(i) ? `${colourOf(i)}33` : 'none'} stroke={colourOf(i) ?? (c.sure < SURE ? '#c62f2f' : '#ffffffcc')} stroke-width={Math.max(size.w, size.h) / (colourOf(i) ? 160 : 320)} stroke-dasharray={c.sure < SURE && !colourOf(i) ? `${size.w / 80}` : undefined} />
						{/each}
					</svg>
				{/if}
				{#if busy}<div class="busy"><Spinner label="Reading the cards" /></div>{/if}
			</div>
		{/if}

		{#if result && result.triples.length > 1}
			<div class="chips">
				<Button size="sm" variant={chosen == null ? 'filled' : 'outlined'} onclick={() => (chosen = null)}>All</Button>
				{#each result.triples as _, k (k)}
					<Button size="sm" variant={chosen === k ? 'filled' : 'outlined'} onclick={() => (chosen = k)}><span class="dot" style="background: {COLOURS[k % COLOURS.length]}"></span>Triple {k + 1}</Button>
				{/each}
			</div>
		{/if}

		{#if result}
			{#each shown as t, k (t.join())}
				<div class="triple">
					<span class="dot" style="background: {COLOURS[(chosen ?? k) % COLOURS.length]}"></span>
					{#each t as i (i)}<div class="mini" title={describe(result.cards[i].card)}><CardFace card={result.cards[i].card} uid="t{k}-{i}" /></div>{/each}
					{#if t.some((i) => result!.cards[i].sure < SURE)}<span class="muted small">maybe</span>{/if}
				</div>
			{/each}
			{#if showAll}
				<div class="all">
					{#each result.cards as c, i (i)}
						<div class={['mini', { unsure: c.sure < SURE }]} title="{describe(c.card)} ({Math.round(c.sure * 100)}% sure)"><CardFace card={c.card} uid="a{i}" /></div>
					{/each}
				</div>
				<p class="muted small">Cards drawn in the app's own style. Red dashed outlines on the photo are cards the reader wasn't sure of.</p>
			{/if}
			{#if result.backend}<p class="muted small">Read on this device with {result.backend}.</p>{/if}
		{/if}
	</div>
</Container>

<style>
	.page { display: flex; flex-direction: column; gap: 1rem; padding: 1rem 0 6rem; }
	.muted { color: var(--tr-on-surface-variant); margin: 0; }
	.small { font-size: 0.85rem; }
	.actions { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; }
	.verdict { font-size: 1.15rem; }
	.title { display: flex; align-items: center; gap: 0.75rem; }
	.photo { position: relative; border-radius: 12px; overflow: hidden; background: var(--tr-surface-container); }
	.photo img { display: block; width: 100%; height: auto; }
	.photo svg { position: absolute; inset: 0; width: 100%; height: 100%; }
	.busy { position: absolute; inset: 0; display: grid; place-items: center; background: rgb(0 0 0 / 0.25); }
	.chips { display: flex; gap: 0.5rem; flex-wrap: wrap; }
	.dot { display: inline-block; width: 0.8rem; height: 0.8rem; border-radius: 50%; margin-right: 0.35rem; flex: none; }
	.triple, .all { display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap; }
	.mini { width: 48px; height: 72px; background: var(--card-face); border: 1px solid var(--card-edge); border-radius: 6px; padding: 2px; }
	.mini.unsure { border: 2px dashed var(--bad); }
</style>
