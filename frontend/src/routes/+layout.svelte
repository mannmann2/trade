<script lang="ts">
  import '../app.css';
  import { onMount } from 'svelte';
  import { page } from '$app/stores';
  import { goto } from '$app/navigation';
  import { auth, getToken, setToken } from '$lib/api';
  import CommandPalette from '$lib/CommandPalette.svelte';

  let { children } = $props();

  let authed = $state<boolean | null>(null);
  let now = $state(new Date());
  let paletteOpen = $state(false);

  const NAV = [
    { href: '/',            label: 'Research',    key: 'R' },
    { href: '/portfolio',   label: 'Portfolio',   key: 'P' },
    { href: '/politicians', label: 'Politicians', key: 'L' },
    { href: '/funds',       label: 'Funds',       key: 'F' },
    { href: '/earnings',    label: 'Earnings',    key: 'E' }
  ];

  let password = $state('');
  let loginError = $state('');
  let loggingIn = $state(false);

  onMount(() => {
    (async () => {
      const token = getToken();
      if (!token) { authed = false; return; }
      try { await auth.verify(); authed = true; }
      catch { setToken(null); authed = false; }
    })();
    const tick = setInterval(() => now = new Date(), 30000);
    return () => clearInterval(tick);
  });

  function onKey(e: KeyboardEvent) {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      paletteOpen = !paletteOpen;
    }
  }

  async function doLogin(e: SubmitEvent) {
    e.preventDefault();
    loginError = '';
    loggingIn = true;
    try {
      const { token } = await auth.login(password);
      setToken(token);
      authed = true;
      password = '';
    } catch (err: any) {
      loginError = err?.body?.detail ?? 'login failed';
    } finally {
      loggingIn = false;
    }
  }

  async function doLogout() {
    try { await auth.logout(); } catch {}
    setToken(null);
    authed = false;
    goto('/', { invalidateAll: true });
  }

  function isActive(href: string): boolean {
    if (href === '/') return $page.url.pathname === '/' || $page.url.pathname.startsWith('/research');
    return $page.url.pathname.startsWith(href);
  }
</script>

<svelte:window onkeydown={onKey} />

{#if authed === null}
  <div class="min-h-screen flex items-center justify-center" style="color:var(--ink-mute);font-size:11px"><span>loading…</span></div>
{:else if !authed}
  <div class="min-h-screen flex items-center justify-center px-4">
    <form onsubmit={doLogin} class="w-full max-w-[320px] p-6 border rounded" style="border-color:var(--rule);background:var(--paper-2)">
      <div class="flex items-center gap-2 mb-1">
        <svg viewBox="0 0 100 100" width="20" height="20" style="flex-shrink:0">
          <path d="M 68 4 L 96 4 L 96 32" fill="none" stroke="#e6c456" stroke-width="10" stroke-linecap="square"/>
          <path d="M 32 96 L 4 96 L 4 68" fill="none" stroke="#e6c456" stroke-width="10" stroke-linecap="square"/>
          <circle cx="50" cy="50" r="14" fill="#ff6b6b"/>
        </svg>
        <span class="font-semibold tracking-tight text-[14px]">trade-dash</span>
      </div>
      <div class="text-xs mb-5" style="color:var(--ink-mute)">Enter password to continue.</div>
      <input type="password" bind:value={password} placeholder="password" class="input mb-3" autocomplete="current-password" />
      <button type="submit" class="btn btn-accent w-full justify-center" disabled={loggingIn || !password}>
        {loggingIn ? 'signing in…' : 'Sign in'}
      </button>
      {#if loginError}<div class="mt-3 text-xs" style="color:var(--negative)">{loginError}</div>{/if}
    </form>
  </div>
{:else}
  <div class="min-h-screen">
    <header class="app-header sticky top-0 z-30 backdrop-blur" style="background:rgba(13,17,23,0.92);border-bottom:1px solid var(--rule)">
      <div class="max-w-[1440px] mx-auto px-3 sm:px-6 min-h-12 py-1.5 sm:py-0 sm:h-12 flex flex-wrap items-center gap-x-4 gap-y-1.5 sm:gap-7">
        <a href="/" class="flex items-center gap-2 group" data-sveltekit-noscroll>
          <svg viewBox="0 0 100 100" width="20" height="20" style="flex-shrink:0">
            <path d="M 68 4 L 96 4 L 96 32" fill="none" stroke="#e6c456" stroke-width="10" stroke-linecap="square"/>
            <path d="M 32 96 L 4 96 L 4 68" fill="none" stroke="#e6c456" stroke-width="10" stroke-linecap="square"/>
            <circle cx="50" cy="50" r="14" fill="#ff6b6b"/>
          </svg>
          <span class="font-semibold tracking-tight text-[13px]">trade-dash</span>
          <span class="text-[10px] font-mono ml-1" style="color:var(--ink-mute)">v0.2</span>
        </a>
        <nav class="order-last sm:order-none w-full sm:w-auto flex items-center gap-0.5 overflow-x-auto -mx-3 px-3 sm:mx-0 sm:px-0 sm:overflow-visible">
          {#each NAV as item}
            <a href={item.href}
               class="flex-shrink-0 px-2.5 py-1 text-[11px] font-medium rounded transition-colors whitespace-nowrap"
               style:color={isActive(item.href) ? 'var(--ink)' : 'var(--ink-2)'}
               style:background={isActive(item.href) ? 'var(--paper-2)' : 'transparent'}>
              {item.label}
              <span class="kbd ml-1.5 hidden sm:inline" style="font-size:8px;padding:0 3px">{item.key}</span>
            </a>
          {/each}
        </nav>
        <button onclick={() => paletteOpen = true}
          class="ml-auto flex items-center gap-2 px-2.5 py-1 text-[11px] rounded border"
          style="border-color:var(--rule);background:var(--paper-2);color:var(--ink-mute)">
          <span style="opacity:0.6">⌕</span>
          <span class="hidden md:inline">Jump to ticker, action…</span>
          <span class="kbd ml-2 hidden md:inline" style="font-size:9px">⌘K</span>
        </button>
        <div class="flex items-center gap-2 text-[10px] font-mono" style="color:var(--ink-mute)">
          <span class="inline-block w-1.5 h-1.5 rounded-full" style="background:var(--positive)"></span>
          <span class="hidden sm:inline">MKT OPEN</span>
          <span class="hidden sm:inline">·</span>
          <span class="hidden sm:inline">{now.toUTCString().slice(17, 22)} UTC</span>
          <button class="btn sm:ml-2" style="padding:2px 6px;font-size:10px" onclick={doLogout} title="sign out">⏻</button>
        </div>
      </div>
    </header>

    <main class="max-w-[1440px] mx-auto px-3 sm:px-6 py-4 sm:py-5">
      {@render children?.()}
    </main>

    <CommandPalette bind:open={paletteOpen} onClose={() => paletteOpen = false} />
  </div>
{/if}
