<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { onDestroy } from 'svelte';
	import { Button, Dialog, SegmentedControl, Switch } from '@ruckc/truss-ui';
	import CardFace from '#lib/CardFace.svelte';
	import { claim, findSets, hint, newGame, type Game, type Mode } from '#lib/set.ts';

	let { data } = $props();

	let g: Game = $state(newGame('normal'));
	let picks: number[] = $state([]);
	let flash = $state<{ kind: 'good' | 'bad'; at: number[] } | null>(null);
	let hinted: number[] = $state([]);
	let hintLevel = 0;
	let showCount = $state(false);
	let started = $state(Date.now());
	let now = $state(Date.now());
	let finished = $state<number | null>(null);
	let best = $state<number | null>(null);
	let done = $state(false);

	const tick = setInterval(() => (now = Date.now()), 1000);
	onDestroy(() => clearInterval(tick));

	const key = (m: Mode) => `triples-best-${m}`;
	function start(mode: Mode) {
		g = newGame(mode);
		picks = []; hinted = []; hintLevel = 0; flash = null; done = false; finished = null;
		started = now = Date.now();
		best = Number(localStorage.getItem(key(mode))) || null;
	}
	$effect(() => start(data.mode));

	const onTable = $derived(findSets(g.board).length);
	const elapsed = $derived(Math.floor(((finished ?? now) - started) / 1000));
	const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
	const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

	function tap(i: number) {
		if (g.over || flash) return;
		picks = picks.includes(i) ? picks.filter((p) => p !== i) : [...picks, i];
		if (picks.length < 3) return;
		const at = picks;
		const ok = claim(g, at);
		picks = [];
		if (ok) { hinted = []; hintLevel = 0; }
		flash = { kind: ok ? 'good' : 'bad', at: ok ? [] : at };
		setTimeout(() => (flash = null), ok ? 350 : 600);
		if (g.over) finish();
	}

	function finish() {
		finished = Date.now();
		const t = Math.floor((finished - started) / 1000);
		if (!best || t < best) { best = t; localStorage.setItem(key(g.mode), String(t)); }
		done = true;
	}

	function askHint() {
		hintLevel = Math.min(3, hintLevel + 1);
		hinted = hint(g, hintLevel);
	}

	function onkey(e: KeyboardEvent) {
		if (e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return;
		const k = '123456789qwertyuiopasdfghjkl'.indexOf(e.key.toLowerCase());
		if (k >= 0 && k < g.board.length) tap(k);
		if (e.key === 'Escape') picks = [];
	}
</script>

<svelte:head><title>{data.mode === 'easy' ? 'Easy' : 'Normal'} game · Triples</title></svelte:head>
<svelte:window onkeydown={onkey} />

<div class="play">
	<div class="bar">
		<SegmentedControl label="Game" size="sm" value={data.mode} options={[{ value: 'easy', label: 'Easy' }, { value: 'normal', label: 'Normal' }]} onchange={(v) => goto(resolve('/play/[mode]', { mode: v }))} />
		<div class="stats" aria-live="polite">
			<span title="Time">{clock(elapsed)}</span>
			<span title="Triples found"><strong>{g.found.length}</strong> found</span>
			<span title="Cards left in the deck">{g.stock.length} in deck</span>
			{#if showCount}<span class="count">{onTable} on table</span>{/if}
		</div>
	</div>

	<div class={['board', { wide: g.board.length > 12, shake: flash?.kind === 'bad', good: flash?.kind === 'good' }]}>
		{#each g.board as c, i (c ?? `gap-${i}`)}
			{#if c != null}
				<button
					class={['card', { picked: picks.includes(i), bad: flash?.at.includes(i), hinted: hinted.includes(i) }]}
					aria-pressed={picks.includes(i)}
					onclick={() => tap(i)}
				>
					<CardFace card={c} uid="b{c}" landscape />
				</button>
			{:else}
				<div class="card empty"></div>
			{/if}
		{/each}
	</div>

	<div class="tools">
		<Button variant="tonal" icon="help" onclick={askHint} disabled={g.over}>Hint</Button>
		<Button variant="outlined" icon="refresh" onclick={() => start(data.mode)}>New game</Button>
		<Switch bind:checked={showCount} label="Show how many" />
	</div>
	{#if g.mistakes || g.hints}<p class="muted">{[g.mistakes && plural(g.mistakes, 'miss', 'misses'), g.hints && plural(g.hints, 'hint', 'hints')].filter(Boolean).join(' · ')}</p>{/if}
</div>

<Dialog bind:open={done} title="Deck cleared">
	<p>You found <strong>{g.found.length}</strong> triples in <strong>{clock(elapsed)}</strong>{g.mistakes ? `, with ${plural(g.mistakes, 'miss', 'misses')}` : ''}{g.hints ? ` and ${plural(g.hints, 'hint', 'hints')}` : ''}.</p>
	{#if best != null}<p>Best {data.mode} time on this device: {clock(best)}.</p>{/if}
	{#snippet footer()}
		<Button onclick={() => start(data.mode)} icon="play">Play again</Button>
	{/snippet}
</Dialog>

<style>
	.play { display: flex; flex-direction: column; gap: 0.75rem; padding: 0.75rem; max-width: 960px; width: 100%; margin: 0 auto; box-sizing: border-box; padding-bottom: 5rem; }
	.bar { display: flex; flex-wrap: wrap; gap: 0.75rem; align-items: center; justify-content: space-between; }
	.stats { display: flex; gap: 1rem; font-variant-numeric: tabular-nums; color: var(--tr-on-surface-variant); }
	.stats strong { color: var(--tr-on-surface); }
	.count { color: var(--pick); }
	/* Portrait phones: three across. Wider screens: four or more across, like cards laid on a table. */
	.board { display: grid; gap: clamp(6px, 1.5vw, 14px); grid-template-columns: repeat(3, 1fr); }
	@media (min-width: 640px) { .board { grid-template-columns: repeat(4, 1fr); } .board.wide { grid-template-columns: repeat(5, 1fr); } }
	@media (min-width: 900px) { .board.wide { grid-template-columns: repeat(6, 1fr); } }
	.card { aspect-ratio: 3 / 2; justify-self: center; width: 100%; max-width: 200px; padding: 3% 5%; background: var(--card-face); border: 2px solid var(--card-edge); border-radius: 10px; cursor: pointer; transition: transform 0.12s, border-color 0.12s, box-shadow 0.12s; box-shadow: 0 1px 3px rgb(0 0 0 / 0.1); }
	.card:hover { transform: translateY(-2px); }
	.card:focus-visible { outline: 3px solid var(--pick); outline-offset: 2px; }
	.card.picked { border-color: var(--pick); box-shadow: 0 0 0 3px color-mix(in srgb, var(--pick) 35%, transparent); transform: translateY(-3px); }
	.card.hinted { border-color: var(--hint); box-shadow: 0 0 0 3px color-mix(in srgb, var(--hint) 40%, transparent); }
	.card.bad { border-color: var(--bad); }
	.card.empty { visibility: hidden; cursor: default; }
	.board.shake { animation: shake 0.35s; }
	.board.good { animation: pop 0.35s; }
	@keyframes shake { 25% { transform: translateX(-6px); } 75% { transform: translateX(6px); } }
	@keyframes pop { 50% { filter: brightness(1.06); } }
	@media (prefers-reduced-motion: reduce) { .board.shake, .board.good { animation: none; } .card { transition: none; } }
	.tools { display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap; }
	.muted { color: var(--tr-on-surface-variant); margin: 0; }
</style>
