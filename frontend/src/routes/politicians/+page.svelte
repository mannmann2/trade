<script lang="ts">
  import { onMount } from 'svelte';
  import { congress } from '$lib/api';
  import type { LegislatorTrade, TickerAggregate, LegislatorDetail } from '$lib/types';
  import Heatmap from '$lib/charts/Heatmap.svelte';
  import LegislatorPanel from '$lib/politicians/LegislatorPanel.svelte';

  let trades = $state<LegislatorTrade[]>([]);
  let agg = $state<TickerAggregate[]>([]);
  let loading = $state(true);
  let error = $state('');

  let focused = $state<LegislatorDetail | null>(null);
  let focusedLoading = $state(false);

  let filterParty = $state<'all' | 'R' | 'D' | 'I'>('all');
  let filterChamber = $state<'all' | 'House' | 'Senate'>('all');
  let filterSide = $state<'all' | 'buy' | 'sell'>('all');
  let filterDays = $state<0 | 30 | 60 | 90>(90);
  let filterTicker = $state('');
  let search = $state('');
  let ingesting = $state(false);
  let ingestingStats = $state(false);

  onMount(() => { void refresh(); });

  async function refresh() {
    loading = true; error = '';
    try {
      const [tr, ag] = await Promise.all([
        congress.trades({ days: 180, limit: 5000 }),
        congress.aggregate(180)
      ]);
      trades = tr;
      agg = ag;
    } catch (e: any) {
      error = e?.body?.detail ?? String(e?.message ?? e);
    } finally { loading = false; }
  }

  let ingestResult = $state<{ new: number; total: number } | null>(null);
  let statsResult = $state<{ ok: number; failed: number } | null>(null);

  async function ingest() {
    ingesting = true; error = ''; ingestResult = null;
    try {
      const r = await congress.ingestTrades();
      ingestResult = r;
      await refresh();
    }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { ingesting = false; }
  }

  async function ingestStats() {
    ingestingStats = true; error = ''; statsResult = null;
    try {
      const r = await congress.ingestStats();
      statsResult = r;
    }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { ingestingStats = false; }
  }

  async function openLegislator(bioguide_id: string | null) {
    if (!bioguide_id) { error = 'No legislator ID mapped for this trade — click ↻ Congress stats to refresh'; return; }
    focusedLoading = true;
    try { focused = await congress.legislator(bioguide_id); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { focusedLoading = false; }
  }

  let cutoffDate = $derived.by(() => {
    if (!filterDays) return '';
    const d = new Date();
    d.setDate(d.getDate() - filterDays);
    return d.toISOString().slice(0, 10);
  });

  let tradesInWindow = $derived(
    cutoffDate ? trades.filter(t => (t.published_date ?? t.traded_date ?? '') >= cutoffDate) : trades
  );

  let filteredTrades = $derived(tradesInWindow.filter(t => {
    if (filterTicker && t.ticker !== filterTicker) return false;
    if (filterParty !== 'all' && (t.party ?? '').slice(0, 1) !== filterParty) return false;
    if (filterChamber !== 'all' && t.chamber !== filterChamber) return false;
    if (filterSide !== 'all' && t.side !== filterSide) return false;
    if (search) {
      const q = search.toLowerCase();
      if (!(t.full_name ?? '').toLowerCase().includes(q) && !(t.ticker ?? '').toLowerCase().includes(q)) return false;
    }
    return true;
  }));

  // Heatmap source: all filters except the time window (always shows full 26w)
  let heatmapTrades = $derived(trades.filter(t => {
    if (filterTicker && t.ticker !== filterTicker) return false;
    if (filterParty !== 'all' && (t.party ?? '').slice(0, 1) !== filterParty) return false;
    if (filterChamber !== 'all' && t.chamber !== filterChamber) return false;
    if (filterSide !== 'all' && t.side !== filterSide) return false;
    if (search) {
      const q = search.toLowerCase();
      if (!(t.full_name ?? '').toLowerCase().includes(q) && !(t.ticker ?? '').toLowerCase().includes(q)) return false;
    }
    return true;
  }));

  // Heatmap: ticker × week (always last 26 weeks regardless of period filter)
  let heatmap = $derived.by(() => {
    const weeks = 26;
    const now = new Date();
    const tickerCounts: Record<string, number> = {};
    heatmapTrades.forEach(t => { if (t.ticker) tickerCounts[t.ticker] = (tickerCounts[t.ticker] ?? 0) + 1; });
    const tickers = Object.entries(tickerCounts).sort((a, b) => b[1] - a[1]).slice(0, 15).map(([t]) => t);
    const grid: Record<string, number[]> = {};
    tickers.forEach(t => { grid[t] = new Array(weeks).fill(0); });
    heatmapTrades.forEach(t => {
      if (!t.ticker || !grid[t.ticker]) return;
      const d = t.published_date ?? t.traded_date;
      if (!d) return;
      const dt = new Date(d).getTime();
      const daysAgo = Math.floor((now.getTime() - dt) / 86400000);
      const w = weeks - 1 - Math.floor(daysAgo / 7);
      if (w >= 0 && w < weeks) grid[t.ticker][w]++;
    });
    return { tickers, weeks, grid };
  });

  let sortCol = $state('traded_date');
  let sortDir = $state<'asc' | 'desc'>('desc');

  function toggleSort(col: string) {
    if (sortCol === col) { sortDir = sortDir === 'asc' ? 'desc' : 'asc'; }
    else { sortCol = col; sortDir = col === 'lag' ? 'asc' : 'desc'; }
  }

  function parseAmount(s: string | null | undefined): number {
    if (!s) return 0;
    const m = s.match(/\$([\d.]+)([KMB]?)/);
    if (!m) return 0;
    const n = parseFloat(m[1]);
    return n * (m[2] === 'K' ? 1e3 : m[2] === 'M' ? 1e6 : m[2] === 'B' ? 1e9 : 1);
  }

  function colVal(t: LegislatorTrade, col: string): string | number {
    if (col === 'name') return t.full_name ?? '';
    if (col === 'ticker') return t.ticker ?? '';
    if (col === 'side') return t.side ?? '';
    if (col === 'traded_date') return t.traded_date ?? '';
    if (col === 'lag') return t.filed_lag_days ?? Infinity;
    if (col === 'amount') return parseAmount(t.amount_range);
    if (col === 'price') return t.price ?? 0;
    return '';
  }

  let sortedTrades = $derived.by(() => {
    const arr = [...filteredTrades];
    arr.sort((a, b) => {
      const av = colVal(a, sortCol), bv = colVal(b, sortCol);
      let cmp = av < bv ? -1 : av > bv ? 1 : 0;
      if (sortDir === 'desc') cmp = -cmp;
      if (cmp !== 0) return cmp;
      // tiebreakers: traded_date DESC → amount DESC → lag ASC
      if (sortCol !== 'traded_date') { const d = (b.traded_date ?? '') < (a.traded_date ?? '') ? -1 : (b.traded_date ?? '') > (a.traded_date ?? '') ? 1 : 0; if (d) return d; }
      if (sortCol !== 'amount') { const d = parseAmount(b.amount_range) - parseAmount(a.amount_range); if (d) return d; }
      if (sortCol !== 'lag') { return (a.filed_lag_days ?? Infinity) - (b.filed_lag_days ?? Infinity); }
      return 0;
    });
    return arr;
  });

  const thClass = (col: string) => `cursor-pointer select-none${sortCol === col ? ' sort-active' : ''}`;
  const sortInd = (col: string) => sortCol === col ? (sortDir === 'asc' ? ' ↑' : ' ↓') : '';

  let periodLabel = $derived(filterDays ? `${filterDays}d` : 'all');

  // Top tickers panel: respects all filters including the time window
  let topTickersPanel = $derived.by(() => {
    const acc: Record<string, { buys: number; sells: number; members: Set<string> }> = {};
    filteredTrades.forEach(t => {
      if (!t.ticker) return;
      if (!acc[t.ticker]) acc[t.ticker] = { buys: 0, sells: 0, members: new Set() };
      if (t.side === 'buy') acc[t.ticker].buys++;
      else if (t.side === 'sell') acc[t.ticker].sells++;
      if (t.full_name) acc[t.ticker].members.add(t.full_name);
    });
    return Object.entries(acc)
      .map(([ticker, r]) => ({ ticker, buys: r.buys, sells: r.sells, total: r.buys + r.sells, unique_legislators: r.members.size }))
      .sort((a, b) => b.total - a.total)
      .slice(0, 10);
  });
  let buyN = $derived(tradesInWindow.filter(t => t.side === 'buy').length);
  let sellN = $derived(tradesInWindow.filter(t => t.side === 'sell').length);
  let bipartisan = $derived(agg.filter(a => a.unique_parties > 1).length);
  let medianLag = $derived.by(() => {
    const lags = tradesInWindow.map(t => t.filed_lag_days).filter((v): v is number => v != null).sort((a, b) => a - b);
    if (!lags.length) return null;
    return lags[Math.floor(lags.length / 2)];
  });
</script>

<div data-screen-label="Politicians">
  <header class="flex flex-wrap items-end justify-between gap-3 mb-5">
    <div>
      <h1 class="text-[22px] font-bold tracking-tight">Politicians</h1>
      <div class="text-[11px] mt-0.5" style="color:var(--ink-mute)">
        Capitol Trades disclosures
        {#if medianLag != null}· median lag <span class="font-mono" style="color:var(--ink-2)">{medianLag}d</span>{/if}
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <button class="btn" onclick={ingestStats} disabled={ingestingStats}>{ingestingStats ? 'fetching…' : '↻ Congress stats'}</button>
      {#if statsResult}
        <span class="text-[10px] font-mono" style="color:var(--ink-mute)">
          {statsResult.ok} updated{statsResult.failed ? ` · ${statsResult.failed} failed` : ''}
        </span>
      {/if}
      <button class="btn" onclick={ingest} disabled={ingesting}>
        {ingesting ? 'ingesting…' : '↻ Ingest trades'}
      </button>
      {#if ingestResult}
        <span class="text-[10px] font-mono" style="color:var(--ink-mute)">
          +{ingestResult.new} new · {ingestResult.total.toLocaleString()} total
        </span>
      {/if}
    </div>
  </header>

  {#if loading}
    <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">loading…</div>
  {:else}
    <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 mb-6">
      {#each [
        { lbl: `Trades · ${periodLabel}`, val: tradesInWindow.length.toLocaleString(), sub: `${new Set(tradesInWindow.map(t => t.full_name)).size} members` },
        { lbl: 'Buy / Sell', val: `${buyN} / ${sellN}`, sub: `last ${periodLabel}` },
        { lbl: 'Top ticker', val: agg[0]?.ticker ?? '—', sub: `${agg[0]?.trade_count ?? 0} trades` },
        { lbl: 'Bipartisan', val: bipartisan.toString(), sub: 'multi-party tickers' },
        { lbl: 'PTR median lag', val: medianLag != null ? `${medianLag}d` : '—', sub: 'time-to-disclose' }
      ] as s}
        <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
          <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">{s.lbl}</div>
          <div class="text-[20px] font-mono font-semibold mt-1">{s.val}</div>
          <div class="text-[10px] font-mono mt-0.5" style="color:var(--ink-mute)">{s.sub}</div>
        </div>
      {/each}
    </div>

    {#if heatmap.tickers.length > 0}
      <div class="mb-7 p-4" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="flex items-baseline justify-between mb-3">
          <h2 class="section-label">Activity heatmap · ticker × week (26w)</h2>
          <span class="text-[10px] font-mono" style="color:var(--ink-mute)">
            <span class="inline-block w-2 h-2 mr-1" style="background:var(--accent);opacity:0.3"></span>low
            <span class="inline-block w-2 h-2 mx-1" style="background:var(--accent);opacity:0.6"></span>mid
            <span class="inline-block w-2 h-2 mr-1" style="background:var(--accent);opacity:1"></span>high
          </span>
        </div>
        <Heatmap
          tickers={heatmap.tickers} weeks={heatmap.weeks} grid={heatmap.grid}
          activeTicker={filterTicker}
          onTickerClick={(t) => filterTicker = filterTicker === t ? '' : t}
        />
      </div>
    {/if}

    <div class="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
      <div class="min-w-0">
        <div class="flex items-center gap-2 mb-3 flex-wrap">
          <input type="text" bind:value={search} placeholder="legislator or ticker…" class="input !py-1 !text-[11px] !w-56" />
          {#each [
            { k: 'Period', cur: filterDays, opts: [[0,'All'],[30,'30d'],[60,'60d'],[90,'90d']], onSet: (v: string) => filterDays = +v as any },
            { k: 'Party', cur: filterParty, opts: [['all','All'],['R','R'],['D','D'],['I','I']], onSet: (v: string) => filterParty = v as any },
            { k: 'Chamber', cur: filterChamber, opts: [['all','All'],['House','House'],['Senate','Senate']], onSet: (v: string) => filterChamber = v as any },
            { k: 'Side', cur: filterSide, opts: [['all','All'],['buy','Buy'],['sell','Sell']], onSet: (v: string) => filterSide = v as any }
          ] as f}
            <div class="inline-flex items-center gap-1.5 text-[10px] font-mono">
              <span style="color:var(--ink-mute)" class="uppercase">{f.k}</span>
              <div class="inline-flex rounded overflow-hidden" style="border:1px solid var(--rule)">
                {#each f.opts as [v, l]}
                  <button onclick={() => f.onSet(String(v))} class="px-2 py-0.5"
                    style="background:{f.cur === v ? 'var(--paper-3)' : 'transparent'};color:{f.cur === v ? 'var(--ink)' : 'var(--ink-2)'}">{l}</button>
                {/each}
              </div>
            </div>
          {/each}
          {#if filterTicker}
            <button onclick={() => filterTicker = ''} class="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono rounded" style="background:var(--accent);color:var(--paper);opacity:0.9">
              {filterTicker} ×
            </button>
          {/if}
          <span class="ml-auto text-[10px] font-mono" style="color:var(--ink-mute)">{filteredTrades.length} of {tradesInWindow.length}</span>
        </div>

        <table class="dense-table">
          <thead><tr>
            <th class={thClass('name')} onclick={() => toggleSort('name')}>Legislator{sortInd('name')}</th>
            <th>Pty</th>
            <th>Chamber</th>
            <th class={thClass('ticker')} onclick={() => toggleSort('ticker')}>Ticker{sortInd('ticker')}</th>
            <th class={thClass('side')} onclick={() => toggleSort('side')}>Side{sortInd('side')}</th>
            <th class={thClass('traded_date')} onclick={() => toggleSort('traded_date')}>Traded{sortInd('traded_date')}</th>
            <th class="right {thClass('lag')}" onclick={() => toggleSort('lag')}>Lag{sortInd('lag')}</th>
            <th class="right {thClass('amount')}" onclick={() => toggleSort('amount')}>Amount{sortInd('amount')}</th>
            <th class="right {thClass('price')}" onclick={() => toggleSort('price')}>Price{sortInd('price')}</th>
          </tr></thead>
          <tbody>
            {#each sortedTrades as t}
              <tr class="cursor-pointer" onclick={() => openLegislator(t.bioguide_id)}>
                <td class="hover:underline">{t.full_name}</td>
                <td>{#if t.party}<span class="chip {t.party.startsWith('R') ? 'chip-negative' : 'chip-accent'}">{t.party.slice(0, 1)}</span>{/if}</td>
                <td class="mute">{t.chamber ?? ''} {t.state ? `· ${t.state}` : ''}</td>
                <td class="font-mono font-bold cursor-pointer" style="color:var(--accent)" onclick={(e) => { e.stopPropagation(); filterTicker = filterTicker === t.ticker ? '' : (t.ticker ?? ''); }}>{t.ticker ?? '—'}</td>
                <td><span class={t.side === 'buy' ? 'up' : 'down'}>{t.side ?? ''}</span></td>
                <td class="font-mono mute">{t.traded_date ?? ''}</td>
                <td class="right num mute">{t.filed_lag_days ?? '—'}{t.filed_lag_days != null ? 'd' : ''}</td>
                <td class="right num">{t.amount_range ?? ''}</td>
                <td class="right num">{t.price != null ? `$${t.price.toFixed(2)}` : '—'}</td>
              </tr>
            {/each}
            {#if filteredTrades.length === 0}
              <tr><td colspan="9" class="text-center italic py-6" style="color:var(--ink-mute)">no trades match — try Ingest now or widen filters</td></tr>
            {/if}
          </tbody>
        </table>
      </div>

      <aside class="space-y-6">
        {#if focusedLoading}
          <div class="p-3 text-center text-[11px]" style="color:var(--ink-mute);background:var(--paper-2);border:1px solid var(--rule)">loading legislator…</div>
        {:else if focused}
          <LegislatorPanel detail={focused} onClose={() => focused = null} />
        {:else}
          <div>
            <h2 class="section-label mb-3">Top tickers · {periodLabel} <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {topTickersPanel.length}</span></h2>
            <table class="dense-table">
              <thead><tr><th>Ticker</th><th class="right">B/S</th><th class="right">Mem</th></tr></thead>
              <tbody>
                {#each topTickersPanel as t}
                  <tr>
                    <td class="font-mono font-bold" style="color:var(--accent)">{t.ticker}</td>
                    <td class="right num"><span class="up">{t.buys}</span> / <span class="down">{t.sells}</span></td>
                    <td class="right num mute">{t.unique_legislators}</td>
                  </tr>
                {/each}
                {#if topTickersPanel.length === 0}
                  <tr><td colspan="3" class="text-center italic py-4" style="color:var(--ink-mute)">no data</td></tr>
                {/if}
              </tbody>
            </table>
          </div>
        {/if}
      </aside>
    </div>

    {#if error}<div class="mt-4 text-xs" style="color:var(--negative)">{error}</div>{/if}
  {/if}
</div>
