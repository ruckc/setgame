<script lang="ts">
	import '@ruckc/truss-ui/styles.css';
	import '../app.css';
	import { page } from '$app/state';
	import { resolve } from '$app/paths';
	import { onMount } from 'svelte';
	import { BottomNav, Navbar, NavLink, NavList, SkipLink, Toaster, toasts } from '@ruckc/truss-ui';

	let { children } = $props();
	const links = [
		{ href: resolve('/'), label: 'Home', icon: 'home' },
		{ href: resolve('/play/[mode]', { mode: 'normal' }), label: 'Play', icon: 'play' },
		{ href: resolve('/helper'), label: 'Helper', icon: 'image' },
		{ href: resolve('/rules'), label: 'Rules', icon: 'book' }
	] as const;
	const path = $derived(page.url.pathname);
	const items = $derived(links.map((l) => ({ ...l, current: l.label === 'Play' ? path.includes('/play/') : path === l.href })));

	// SvelteKit registers the service worker. A new version waits until the player chooses to reload, so a game is never cut off.
	onMount(() => {
		if (!('serviceWorker' in navigator)) return;
		let offered = false;
		const offer = (w: ServiceWorker) => {
			if (offered || !navigator.serviceWorker.controller) return; // the very first install needs no reload
			offered = true;
			toasts.push('A new version of Triples is ready.', { timeout: 0, action: { label: 'Reload', run: () => w.postMessage({ type: 'skip-waiting' }) } });
		};
		navigator.serviceWorker.addEventListener('controllerchange', () => offered && location.reload());
		navigator.serviceWorker.getRegistration().then((reg) => {
			if (!reg) return;
			if (reg.waiting) offer(reg.waiting);
			reg.addEventListener('updatefound', () => {
				const w = reg.installing;
				w?.addEventListener('statechange', () => w.state === 'installed' && offer(w));
			});
		});
	});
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
	/* Installed full screen, keep clear of notches and rounded corners. */
	.app { min-height: 100dvh; display: flex; flex-direction: column; padding-left: env(safe-area-inset-left); padding-right: env(safe-area-inset-right); }
	main { flex: 1; display: flex; flex-direction: column; min-height: 0; }
	.brand { font-weight: 700; font-size: 1.15rem; letter-spacing: 0.02em; }
</style>
