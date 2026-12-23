<script lang="ts">
	import '@ruckc/truss-ui/styles.css';
	import '../app.css';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { BottomNav, Navbar, NavLink, NavList, SkipLink, Toaster } from '@ruckc/truss-ui';

	let { children } = $props();
	const links = [
		{ href: resolve('/'), label: 'Home', icon: 'home' },
		{ href: resolve('/play/[mode]', { mode: 'normal' }), label: 'Play', icon: 'play' },
		{ href: resolve('/helper'), label: 'Helper', icon: 'image' },
		{ href: resolve('/rules'), label: 'Rules', icon: 'book' }
	] as const;
	const path = $derived(page.url.pathname);
	const items = $derived(links.map((l) => ({ ...l, current: l.label === 'Play' ? path.includes('/play/') : path === l.href })));
</script>

<div class="app">
	<SkipLink />
	<Navbar sticky brandHref={resolve('/')} menuHiddenBelow={640}>
		{#snippet brand()}<span class="brand">Triples</span>{/snippet}
		{#snippet menu()}
			<NavList label="Main" orientation="horizontal">
				{#each items as l (l.href)}<NavLink href={l.href} current={l.current}>{l.label}</NavLink>{/each}
			</NavList>
		{/snippet}
	</Navbar>
	<Toaster />
	<main id="main">{@render children()}</main>
	<BottomNav items={items.map((l) => ({ ...l }))} label="Main" showBelow={640} />
</div>

<style>
	.app { min-height: 100dvh; display: flex; flex-direction: column; }
	main { flex: 1; display: flex; flex-direction: column; min-height: 0; }
	.brand { font-weight: 700; font-size: 1.15rem; letter-spacing: 0.02em; }
</style>
