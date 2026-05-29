<script lang="ts">
  import { onMount } from 'svelte';
  import { earnings as earningsApi, t212, type EarningsRow } from '$lib/api';

  let rows = $state<EarningsRow[]>([]);
  let heldTickers = $state<Set<string>>(new Set());
  let loading = $state(true);
  let refreshing = $state(false);
  let error = $state('');

  onMount(() => { void load(); });

  async function load() {
    loading = true; error = '';
    try {
      const [up, rec, positions] = await Promise.all([
        earningsApi.upcoming(30),
        earningsApi.recent(14),
        t212.positions().catch(() => [] as any[])
      ]);
      // Merge upcoming + recently-reported, de-duping on ticker|date and
      // preferring the row that carries actuals.
      const byKey = new Map<string, EarningsRow>();
      for (const e of [...rec, ...up]) {
        const k = `${e.ticker}|${e.report_date}`;
        const existing = byKey.get(k);
        if (!existing || (existing.eps_actual == null && e.eps_actual != null)) byKey.set(k, e);
      }
      rows = [...byKey.values()];
      heldTickers = new Set(positions.map((p: any) => (p.ticker ?? '').split('_')[0]).filter(Boolean));
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { loading = false; }
  }

  // beat/miss status for a reported row
  type BM = 'beat' | 'miss' | 'inline' | null;
  function beatMiss(e: EarningsRow): BM {
    if (e.eps_actual == null) return null;
    const s = e.surprise_pct ?? (e.eps_estimate != null ? e.eps_actual - e.eps_estimate : 0);
    return s > 0 ? 'beat' : s < 0 ? 'miss' : 'inline';
  }
  const bmColor = (b: BM) => b === 'beat' ? 'var(--positive)' : b === 'miss' ? 'var(--negative)' : 'var(--ink-2)';

  async function doRefresh() {
    refreshing = true; error = '';
    try { await earningsApi.refresh(); await load(); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { refreshing = false; }
  }

  // group by week (Sun-anchored)
  let grouped = $derived.by(() => {
    const wks: Record<string, { weekStart: string; items: EarningsRow[] }> = {};
    rows.forEach(e => {
      const d = new Date(e.report_date);
      const sun = new Date(d); sun.setDate(d.getDate() - d.getDay());
      const key = sun.toISOString().slice(0, 10);
      if (!wks[key]) wks[key] = { weekStart: key, items: [] };
      wks[key].items.push(e);
    });
    return Object.values(wks).sort((a, b) => a.weekStart.localeCompare(b.weekStart));
  });

  let thisWeek = $derived.by(() => {
    const now = new Date();
    return rows.filter(e => {
      const d = new Date(e.report_date);
      const days = (d.getTime() - now.getTime()) / 86400000;
      return days >= 0 && days <= 6;
    }).length;
  });
  let heldCount = $derived(rows.filter(e => heldTickers.has(e.ticker)).length);
  let reportedRows = $derived(rows.filter(e => e.eps_actual != null));
  let upcomingCount = $derived(rows.length - reportedRows.length);
  let beatCount = $derived(reportedRows.filter(e => beatMiss(e) === 'beat').length);

  let eSort = $state('report_date');
  let eSortDir = $state<'asc' | 'desc'>('asc');
  function toggleESort(col: string) {
    if (eSort === col) eSortDir = eSortDir === 'asc' ? 'desc' : 'asc';
    else { eSort = col; eSortDir = col === 'eps_estimate' || col === 'held' ? 'desc' : 'asc'; }
  }
  let sortedRows = $derived.by(() => [...rows].sort((a, b) => {
    const av = eSort === 'ticker' ? a.ticker : eSort === 'time_of_day' ? (a.time_of_day ?? '') : eSort === 'eps_estimate' ? (a.eps_estimate ?? -Infinity) : eSort === 'held' ? (heldTickers.has(a.ticker) ? 1 : 0) : a.report_date;
    const bv = eSort === 'ticker' ? b.ticker : eSort === 'time_of_day' ? (b.time_of_day ?? '') : eSort === 'eps_estimate' ? (b.eps_estimate ?? -Infinity) : eSort === 'held' ? (heldTickers.has(b.ticker) ? 1 : 0) : b.report_date;
    const cmp = av < bv ? -1 : av > bv ? 1 : 0;
    return eSortDir === 'desc' ? -cmp : cmp;
  }));
  function eThCls(col: string) { return `cursor-pointer select-none${eSort === col ? ' sort-active' : ''}`; }
  function eInd(col: string) { return eSort === col ? (eSortDir === 'asc' ? ' ↑' : ' ↓') : ''; }
</script>

<div data-screen-label="Earnings">
  <header class="flex flex-wrap items-end justify-between gap-3 mb-5">
    <div>
      <h1 class="text-[22px] font-bold tracking-tight">Earnings calendar</h1>
      <div class="text-[11px] mt-0.5" style="color:var(--ink-mute)">Prior 2 weeks (with beat/miss) → next 30 days · refreshed for held tickers</div>
    </div>
    <button class="btn" onclick={doRefresh} disabled={refreshing}>{refreshing ? 'refreshing…' : '↻ Refresh'}</button>
  </header>

  {#if loading}
    <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">loading…</div>
  {:else}
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Upcoming · 30d</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{upcomingCount}</div>
      </div>
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Reported · 2w</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{reportedRows.length}</div>
        {#if reportedRows.length}<div class="text-[10px] font-mono mt-0.5" style="color:var(--positive)">{beatCount} beat · {reportedRows.length - beatCount} miss/inline</div>{/if}
      </div>
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">From holdings</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{heldCount}</div>
        <div class="text-[10px] font-mono mt-0.5" style="color:var(--ink-mute)">of your positions</div>
      </div>
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">This week</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{thisWeek}</div>
      </div>
    </div>

    {#if rows.length === 0}
      <div class="text-center py-8 italic text-[11px]" style="color:var(--ink-mute)">no upcoming earnings cached — click Refresh after you have positions</div>
    {:else}
      <div class="space-y-6">
        {#each grouped as w}
          <div>
            <div class="text-[10px] font-mono uppercase tracking-[0.12em] font-bold mb-2 flex items-baseline gap-3" style="color:var(--ink-2)">
              <span>Week of {w.weekStart}</span>
              <span class="font-normal" style="color:var(--ink-mute)">· {w.items.length} {w.items.length === 1 ? 'report' : 'reports'}</span>
              <div class="flex-1 h-px" style="background:var(--rule)"></div>
            </div>
            <div class="-mx-3 px-3 sm:mx-0 sm:px-0 overflow-x-auto">
            <div class="grid grid-cols-7 gap-2 min-w-[640px] sm:min-w-0">
              {#each Array.from({ length: 7 }) as _, di}
                {@const d = (() => { const x = new Date(w.weekStart); x.setDate(x.getDate() + di); return x; })()}
                {@const ds = d.toISOString().slice(0, 10)}
                {@const events = w.items.filter(e => e.report_date === ds)}
                <div class="p-2 min-h-[110px]" style="background:{events.length ? 'var(--paper-2)' : 'transparent'};border:1px solid var(--rule)">
                  <div class="flex items-baseline justify-between mb-1">
                    <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{d.toLocaleDateString('en-US', { weekday: 'short' })}</span>
                    <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{ds.slice(8)}</span>
                  </div>
                  <div class="space-y-1">
                    {#each events as e}
                      {@const held = heldTickers.has(e.ticker)}
                      {@const bm = beatMiss(e)}
                      <div class="p-1.5" style="background:{held ? 'rgba(79,140,255,0.08)' : 'var(--paper-3)'};border-left:2px solid {bm ? bmColor(bm) : held ? 'var(--accent)' : 'var(--rule)'}">
                        <div class="flex items-baseline justify-between">
                          <span class="font-mono font-bold text-[12px]" style="color:var(--accent)">{e.ticker}</span>
                          {#if e.time_of_day}<span class="text-[8px] font-mono uppercase" style="color:var(--ink-mute)">{e.time_of_day}</span>{/if}
                        </div>
                        {#if bm}
                          <div class="text-[9px] font-mono mt-0.5" style="color:var(--ink)">{e.eps_actual?.toFixed(2)} <span style="color:var(--ink-mute)">vs {e.eps_estimate?.toFixed(2)}</span></div>
                          <div class="mt-0.5 flex items-center gap-1">
                            <span class="text-[8px] font-mono uppercase font-bold tracking-wider" style="color:{bmColor(bm)}">{bm}</span>
                            {#if e.surprise_pct != null}<span class="text-[8px] font-mono" style="color:{bmColor(bm)}">{e.surprise_pct >= 0 ? '+' : ''}{e.surprise_pct.toFixed(1)}%</span>{/if}
                          </div>
                        {:else if e.eps_estimate != null}
                          <div class="text-[9px] font-mono mt-0.5" style="color:var(--ink-2)">EPS est ${e.eps_estimate.toFixed(2)}</div>
                        {/if}
                        {#if held}<div class="mt-1 text-[8px] font-mono uppercase tracking-wider" style="color:var(--accent)">◆ held</div>{/if}
                      </div>
                    {/each}
                  </div>
                </div>
              {/each}
            </div>
            </div>
          </div>
        {/each}
      </div>

      <section class="mt-8">
        <h2 class="section-label mb-3">Detail · table view</h2>
        <table class="dense-table">
          <thead><tr>
            <th class={eThCls('report_date')} onclick={() => toggleESort('report_date')}>Date{eInd('report_date')}</th>
            <th class={eThCls('time_of_day')} onclick={() => toggleESort('time_of_day')}>Time{eInd('time_of_day')}</th>
            <th class={eThCls('ticker')} onclick={() => toggleESort('ticker')}>Ticker{eInd('ticker')}</th>
            <th class="right {eThCls('eps_estimate')}" onclick={() => toggleESort('eps_estimate')}>EPS est{eInd('eps_estimate')}</th>
            <th class="right">EPS act</th>
            <th class="right">Surprise</th>
            <th>Result</th>
            <th class={eThCls('held')} onclick={() => toggleESort('held')}>Held?{eInd('held')}</th>
          </tr></thead>
          <tbody>
            {#each sortedRows as e}
              {@const bm = beatMiss(e)}
              <tr>
                <td class="font-mono">{e.report_date}</td>
                <td class="mute font-mono uppercase">{e.time_of_day ?? '—'}</td>
                <td class="font-mono font-bold" style="color:var(--accent)">{e.ticker}</td>
                <td class="right num">{e.eps_estimate != null ? `$${e.eps_estimate.toFixed(2)}` : '—'}</td>
                <td class="right num">{e.eps_actual != null ? `$${e.eps_actual.toFixed(2)}` : '—'}</td>
                <td class="right num" style="color:{e.surprise_pct != null ? bmColor(bm) : 'var(--ink-mute)'}">{e.surprise_pct != null ? `${e.surprise_pct >= 0 ? '+' : ''}${e.surprise_pct.toFixed(1)}%` : '—'}</td>
                <td>{#if bm}<span class="chip" style="color:{bmColor(bm)};border-color:{bmColor(bm)}">{bm}</span>{:else}<span class="mute">upcoming</span>{/if}</td>
                <td>{#if heldTickers.has(e.ticker)}<span class="chip chip-accent">held</span>{:else}<span class="mute">—</span>{/if}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </section>
    {/if}

    {#if error}<div class="mt-4 text-xs" style="color:var(--negative)">{error}</div>{/if}
  {/if}
</div>
