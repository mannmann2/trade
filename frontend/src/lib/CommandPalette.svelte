<script lang="ts">
  import { goto } from '$app/navigation';
  import { congress, funds as fundsApi, t212 } from '$lib/api';

  interface Props { open: boolean; onClose: () => void }
  let { open = $bindable(), onClose }: Props = $props();

  let q = $state('');
  let sel = $state(0);
  let inputEl: HTMLInputElement | undefined = $state();
  let tickers = $state<string[]>([]);
  let loadedTickers = $state(false);

  type ActionItem =
    | { kind: 'nav';    label: string; keys: string[]; path: string }
    | { kind: 'action'; label: string; keys: string[]; action: string };
  type Item = ActionItem | { kind: 'ticker'; label: string; ticker: string };

  const actions: ActionItem[] = [
    { kind: 'nav',    label: 'Go to Research',     keys: ['research', 'r'], path: '/' },
    { kind: 'nav',    label: 'Go to Portfolio',    keys: ['portfolio', 'p'], path: '/portfolio' },
    { kind: 'nav',    label: 'Go to Politicians',  keys: ['politicians', 'l', 'congress'], path: '/politicians' },
    { kind: 'nav',    label: 'Go to Funds',        keys: ['funds', 'f', '13f'], path: '/funds' },
    { kind: 'nav',    label: 'Go to Earnings',     keys: ['earnings', 'e'], path: '/earnings' },
  ];

  async function loadTickers() {
    if (loadedTickers) return;
    loadedTickers = true;
    const set = new Set<string>();
    const tasks = await Promise.allSettled([
      congress.aggregate(30),
      fundsApi.list(),
      t212.positions()
    ]);
    if (tasks[0].status === 'fulfilled') tasks[0].value.forEach((t: any) => t.ticker && set.add(t.ticker));
    // funds list itself doesn't carry tickers; pull holdings of the first few funds lazily? skip for now.
    if (tasks[2].status === 'fulfilled') tasks[2].value.forEach((p: any) => {
      const t = (p.instrument?.ticker ?? '').split('_')[0];
      if (t) set.add(t);
    });
    tickers = [...set].sort();
  }

  let results = $derived.by<Item[]>(() => {
    const term = q.toLowerCase().trim();
    if (!term) return actions.slice(0, 8);
    const r: Item[] = [];
    actions.forEach(a => {
      if (a.label.toLowerCase().includes(term) || a.keys.some(k => k.startsWith(term))) r.push(a);
    });
    tickers.forEach(t => {
      if (t.toLowerCase().startsWith(term)) r.push({ kind: 'ticker', label: t, ticker: t });
    });
    return r.slice(0, 12);
  });

  $effect(() => { void q; sel = 0; });

  $effect(() => {
    if (open) {
      q = ''; sel = 0;
      setTimeout(() => inputEl?.focus(), 0);
      loadTickers().catch(() => {});
    }
  });

  function pick(item: Item | undefined) {
    if (!item) return;
    if (item.kind === 'nav') goto(item.path);
    else if (item.kind === 'ticker') goto('/?ticker=' + item.ticker);
    onClose();
  }

  function onKey(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === 'Escape') onClose();
    else if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(results.length - 1, sel + 1); }
    else if (e.key === 'ArrowUp')   { e.preventDefault(); sel = Math.max(0, sel - 1); }
    else if (e.key === 'Enter')     { e.preventDefault(); pick(results[sel]); }
  }
</script>

<svelte:window onkeydown={onKey} />

{#if open}
  <div class="fixed inset-0 z-50 flex items-start justify-center pt-[15vh]"
       style="background:rgba(0,0,0,0.5);backdrop-filter:blur(2px)"
       onclick={onClose} role="presentation">
    <div class="w-[560px] max-w-[92vw] rounded-md overflow-hidden"
         style="background:var(--paper-2);border:1px solid var(--rule);box-shadow:0 24px 60px rgba(0,0,0,0.6)"
         onclick={(e) => e.stopPropagation()} role="presentation">
      <div class="flex items-center gap-2 px-3 py-2.5 border-b" style="border-color:var(--rule)">
        <span style="color:var(--ink-mute)">⌕</span>
        <input bind:this={inputEl} bind:value={q}
          placeholder="ticker, page…"
          class="flex-1 bg-transparent outline-none text-[13px]" style="color:var(--ink)" />
        <span class="kbd">esc</span>
      </div>
      <div class="max-h-[60vh] overflow-y-auto py-1">
        {#if results.length === 0}
          <div class="px-3 py-6 text-center text-[11px]" style="color:var(--ink-mute)">no matches</div>
        {/if}
        {#each results as r, i}
          <div onmouseenter={() => sel = i} onclick={() => pick(r)} role="presentation"
            class="flex items-center gap-3 px-3 py-1.5 cursor-pointer text-[12px]"
            style="background:{i === sel ? 'var(--paper-3)' : 'transparent'}">
            <span class="w-12 text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">
              {r.kind === 'ticker' ? 'jump' : r.kind}
            </span>
            <span style="color:var(--ink)" class={r.kind === 'ticker' ? 'font-mono font-bold' : ''}>{r.label}</span>
            {#if i === sel}<span class="ml-auto kbd">↵</span>{/if}
          </div>
        {/each}
      </div>
      <div class="px-3 py-2 flex items-center gap-3 text-[9px] font-mono" style="border-top:1px solid var(--rule);color:var(--ink-mute)">
        <span><span class="kbd">↑↓</span> navigate</span>
        <span><span class="kbd">↵</span> select</span>
        <span><span class="kbd">esc</span> close</span>
      </div>
    </div>
  </div>
{/if}
