<script lang="ts">
  import { onMount } from 'svelte';
  import { funds as fundsApi } from '$lib/api';
  import type { Fund, FundDiff, FundHolding, TickerConsensus, TopTicker } from '$lib/types';
  import FlowBars from '$lib/charts/FlowBars.svelte';
  import OverlapMatrix from '$lib/charts/OverlapMatrix.svelte';

  let tab = $state<'fund' | 'ticker' | 'overlap'>('fund');
  let funds = $state<Fund[]>([]);
  let selectedCik = $state<string | null>(null);
  let diff = $state<FundDiff | null>(null);
  let selectedHoldings = $state<FundHolding[]>([]);
  let loading = $state(true);
  let error = $state('');
  let ingesting = $state(false);
  let refreshingCik = $state<string | null>(null);

  // Per-fund sub-view: diff or portfolio
  let fundView = $state<'diff' | 'portfolio'>('diff');

  // Portfolio quarter selector
  let availableQuarters = $state<string[]>([]);
  let portfolioQuarter = $state<string | null>(null);
  let portfolioHoldings = $state<FundHolding[]>([]);
  let quarterLoading = $state(false);
  let portfolioTotal = $derived(portfolioHoldings.reduce((s, h) => s + h.value_usd, 0) || 1);

  async function loadPortfolioQuarter(quarter: string) {
    quarterLoading = true;
    try {
      portfolioHoldings = await fundsApi.holdings(selectedCik!, quarter);
      portfolioQuarter = quarter;
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { quarterLoading = false; }
  }

  // When switching to portfolio view, load available quarters
  $effect(() => {
    if (fundView === 'portfolio' && selectedCik && availableQuarters.length === 0) {
      fundsApi.quarters(selectedCik).then(qs => {
        availableQuarters = qs;
        if (qs.length) portfolioQuarter = qs[0];
      }).catch(() => {});
    }
  });

  async function refreshFund(cik: string) {
    refreshingCik = cik; error = '';
    try {
      await fundsApi.ingestOne(cik, 2);
      await selectFund(cik);
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { refreshingCik = null; }
  }

  // Add fund dialog
  let addOpen = $state(false);
  let addCik = $state('');
  let addName = $state('');
  let addCategory = $state('');
  let addLooking = $state(false);
  let addSaving = $state(false);

  async function lookupCik() {
    const cik = addCik.trim().replace(/^0+/, '').padStart(10, '0');
    if (!cik) return;
    addLooking = true; addName = ''; error = '';
    try {
      const r = await fundsApi.lookup(cik);
      addName = r.name;
    } catch (e: any) { error = `CIK lookup failed: ${e?.body?.detail ?? String(e?.message ?? e)}`; }
    finally { addLooking = false; }
  }

  async function submitAddFund() {
    if (!addCik.trim()) return;
    addSaving = true; error = '';
    try {
      const fund = await fundsApi.add(addCik.trim(), addName || undefined, addCategory || undefined);
      addOpen = false; addCik = ''; addName = ''; addCategory = '';
      await refresh();
      // Auto-ingest the 2 most recent quarters right away
      refreshingCik = fund.cik;
      await fundsApi.ingestOne(fund.cik, 2);
      await selectFund(fund.cik);
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { addSaving = false; refreshingCik = null; }
  }

  async function removeFund(cik: string, name: string) {
    if (!confirm(`Remove "${name}" and all its holdings from tracking?`)) return;
    error = '';
    try {
      await fundsApi.remove(cik);
      if (selectedCik === cik) { selectedCik = null; diff = null; selectedHoldings = []; }
      funds = funds.filter(f => f.cik !== cik);
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
  }

  // Overlap data — fetched on tab switch
  let allHoldings = $state<Record<string, FundHolding[]>>({});
  let overlapLoading = $state(false);

  // Ticker tab
  let tickerInput = $state('NVDA');
  let consensus = $state<TickerConsensus | null>(null);
  let consensusLoading = $state(false);
  let topTickers = $state<TopTicker[]>([]);
  let topTickersLoading = $state(false);

  let selectedFund = $derived(funds.find(f => f.cik === selectedCik) ?? null);

  const fmtM = (usd: number) => usd < 1_000_000 ? `$${(usd / 1_000).toFixed(0)}K` : `$${(usd / 1_000_000).toFixed(0)}M`;
  const fmtB = (usd: number) => usd >= 1e9 ? `$${(usd / 1e9).toFixed(2)}B` : fmtM(usd);
  const fmtShares = (n: number) => Math.abs(n) >= 1_000_000 ? `${(n / 1_000_000).toFixed(2)}M` : Math.abs(n) >= 1_000 ? `${(n / 1_000).toFixed(0)}K` : `${n}`;

  onMount(() => { void refresh(); });

  async function refresh() {
    loading = true; error = '';
    try {
      funds = await fundsApi.list();
      if (funds.length && !selectedCik) await selectFund(funds[0].cik);
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { loading = false; }
  }

  async function selectFund(cik: string) {
    selectedCik = cik;
    diff = null; selectedHoldings = [];
    availableQuarters = []; portfolioQuarter = null; portfolioHoldings = [];
    try {
      const [d, h] = await Promise.all([fundsApi.diff(cik), fundsApi.holdings(cik)]);
      diff = d;
      selectedHoldings = h;
      portfolioHoldings = h; // portfolio view defaults to latest quarter
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
  }

  let dotsTick = $state(0);
  let dotsTimer: ReturnType<typeof setInterval> | null = null;
  const dotsStr = $derived(['.  ', '.. ', '...'][dotsTick % 3]);

  function startDots() { dotsTimer = setInterval(() => dotsTick++, 400); }
  function stopDots()  { if (dotsTimer) { clearInterval(dotsTimer); dotsTimer = null; } dotsTick = 0; }

  async function ingestAll() {
    error = '';
    try {
      const r = await fundsApi.ingestAll();
      if (!r.started) { error = r.reason ?? 'already running'; return; }
      ingesting = true; startDots();
      while (true) {
        await new Promise(res => setTimeout(res, 3000));
        const status = await fundsApi.ingestAllStatus();
        if (!status.running) {
          ingesting = false; stopDots();
          await refresh();
          topTickers = []; await loadTopTickers();
          break;
        }
      }
    } catch (e: any) {
      ingesting = false; stopDots();
      error = e?.body?.detail ?? String(e?.message ?? e);
    }
  }

  let resolving = $state(false);
  let resolveResult = $state<{ retried: number; resolved: number; updated_holdings: number } | null>(null);

  async function resolveCusips() {
    error = '';
    try {
      const r = await fundsApi.resolveCusips();
      if (!r.started) { error = r.reason ?? 'already running'; return; }
      resolving = true; resolveResult = null;
      // Poll until done
      while (true) {
        await new Promise(res => setTimeout(res, 4000));
        const status = await fundsApi.resolveCusipsStatus();
        if (!status.running) {
          resolving = false;
          resolveResult = status.last as any;
          // Refresh top tickers
          topTickers = [];
          await loadTopTickers();
          break;
        }
      }
    } catch (e: any) {
      resolving = false;
      error = e?.body?.detail ?? String(e?.message ?? e);
    }
  }

  async function loadAllHoldings() {
    if (overlapLoading || Object.keys(allHoldings).length === funds.length) return;
    overlapLoading = true;
    try {
      const results = await Promise.all(funds.map(f => fundsApi.holdings(f.cik).catch(() => [] as FundHolding[])));
      const map: Record<string, FundHolding[]> = {};
      funds.forEach((f, i) => { map[f.cik] = results[i]; });
      allHoldings = map;
    } finally { overlapLoading = false; }
  }

  async function loadConsensus() {
    if (!tickerInput) return;
    consensusLoading = true;
    try { consensus = await fundsApi.consensus(tickerInput.toUpperCase()); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { consensusLoading = false; }
  }

  async function loadTopTickers() {
    topTickersLoading = true;
    try { topTickers = await fundsApi.topTickers(30); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { topTickersLoading = false; }
  }

  $effect(() => { if (tab === 'overlap' && funds.length) void loadAllHoldings(); });
  $effect(() => {
    if (tab === 'ticker') {
      if (!consensus) void loadConsensus();
      if (!topTickers.length) void loadTopTickers();
    }
  });

  // Top 5 holdings strip — from selectedHoldings
  let topHoldings = $derived(selectedHoldings.slice(0, 5).map(h => h.ticker ?? h.name.slice(0, 6)));

  // Total port value (selected fund) for % calc
  let portTotal = $derived(selectedHoldings.reduce((s, h) => s + h.value_usd, 0) || 1);

  // Overlap matrix (directional)
  let overlap = $derived.by(() => {
    if (!funds.length || Object.keys(allHoldings).length < funds.length) return null;
    const labels = funds.map(f => f.name.split(' ')[0].slice(0, 8));
    const sets = funds.map(f => new Set((allHoldings[f.cik] ?? []).map(h => h.cusip)));
    const matrix = funds.map((_, i) => funds.map((_, j) => {
      if (i === j) return 100;
      const a = sets[i]; if (a.size === 0) return 0;
      let shared = 0;
      a.forEach(c => { if (sets[j].has(c)) shared++; });
      return (shared / a.size) * 100;
    }));
    // pairs
    const pairs: { a: number; b: number; avg: number; shared: { cusip: string; ticker: string | null; name: string }[] }[] = [];
    for (let i = 0; i < funds.length; i++) for (let j = i + 1; j < funds.length; j++) {
      const avg = (matrix[i][j] + matrix[j][i]) / 2;
      const bSet = sets[j];
      const sharedList = (allHoldings[funds[i].cik] ?? []).filter(h => bSet.has(h.cusip)).slice(0, 12).map(h => ({ cusip: h.cusip, ticker: h.ticker, name: h.name }));
      pairs.push({ a: i, b: j, avg, shared: sharedList });
    }
    pairs.sort((x, y) => y.avg - x.avg);
    // crowded tickers
    const tCounts: Record<string, { ticker: string; funds: string[] }> = {};
    funds.forEach(f => (allHoldings[f.cik] ?? []).forEach(h => {
      const t = h.ticker;
      if (!t) return;
      if (!tCounts[t]) tCounts[t] = { ticker: t, funds: [] };
      const short = f.name.split(' ')[0];
      if (!tCounts[t].funds.includes(short)) tCounts[t].funds.push(short);
    }));
    const crowded = Object.values(tCounts).sort((a, b) => b.funds.length - a.funds.length).slice(0, 12);
    return { labels, matrix, pairs, crowded, fullNames: funds.map(f => f.name) };
  });

  let hoveredPair = $state<NonNullable<typeof overlap>['pairs'][number] | null>(null);
  $effect(() => { if (overlap && !hoveredPair) hoveredPair = overlap.pairs[0] ?? null; });

  // Portfolio holdings sort
  let portHoldSort = $state('value_usd');
  let portHoldDir = $state<'asc' | 'desc'>('desc');
  function togglePortHoldSort(col: string) {
    if (portHoldSort === col) portHoldDir = portHoldDir === 'asc' ? 'desc' : 'asc';
    else { portHoldSort = col; portHoldDir = 'desc'; }
  }
  // Build a cusip → diff-change lookup from the loaded diff, for the Change column
  type DiffChange = { kind: 'new' | 'increased' | 'decreased'; deltaPct: number; deltaShares: number };
  let diffLookup = $derived.by((): Map<string, DiffChange> => {
    const map = new Map<string, DiffChange>();
    if (!diff || diff.error) return map;
    for (const r of diff.added)     map.set(r.cusip, { kind: 'new',       deltaPct: 100,                                    deltaShares: r.new_shares });
    for (const r of diff.increased) map.set(r.cusip, { kind: 'increased', deltaPct: (r.delta_shares / r.old_shares) * 100,  deltaShares: r.delta_shares });
    for (const r of diff.decreased) map.set(r.cusip, { kind: 'decreased', deltaPct: (r.delta_shares / r.old_shares) * 100,  deltaShares: r.delta_shares });
    return map;
  });

  let sortedPortfolio = $derived.by(() => {
    const total = portfolioTotal;
    return [...portfolioHoldings].sort((a, b) => {
      const getType = (h: typeof a) => h.cusip.includes(':') ? h.cusip.split(':')[1] : 'Stock';
      const av = portHoldSort === 'ticker' ? (a.ticker ?? '') : portHoldSort === 'type' ? getType(a) : portHoldSort === 'shares' ? a.shares : portHoldSort === 'pct' ? (a.value_usd / total) : a.value_usd;
      const bv = portHoldSort === 'ticker' ? (b.ticker ?? '') : portHoldSort === 'type' ? getType(b) : portHoldSort === 'shares' ? b.shares : portHoldSort === 'pct' ? (b.value_usd / total) : b.value_usd;
      const cmp = av < bv ? -1 : av > bv ? 1 : 0;
      return portHoldDir === 'desc' ? -cmp : cmp;
    });
  });

  // Diff panel sort — one state per panel (4 panels: added, exited, increased, decreased)
  let diffSortCols = $state(['new_value', 'old_value', 'delta_value', 'delta_value']);
  let diffSortDirs = $state<('asc' | 'desc')[]>(['desc', 'desc', 'desc', 'asc']);
  function toggleDiffSort(pi: number, col: string) {
    if (diffSortCols[pi] === col) diffSortDirs[pi] = diffSortDirs[pi] === 'asc' ? 'desc' : 'asc';
    else { diffSortCols[pi] = col; diffSortDirs[pi] = 'desc'; }
  }

  // Consensus table sort
  let conSortCol = $state('value_usd');
  let conSortDir = $state<'asc' | 'desc'>('desc');
  function toggleConSort(col: string) {
    if (conSortCol === col) conSortDir = conSortDir === 'asc' ? 'desc' : 'asc';
    else { conSortCol = col; conSortDir = 'desc'; }
  }
  let sortedHolders = $derived.by(() => {
    if (!consensus?.holders) return [];
    return [...consensus.holders].sort((a, b) => {
      const av = conSortCol === 'fund_name' ? a.fund_name : conSortCol === 'type' ? (a.put_call ?? 'Stock') : conSortCol === 'status' ? a.status : conSortCol === 'shares' ? a.shares : conSortCol === 'delta_shares' ? (a.delta_shares ?? -Infinity) : conSortCol === 'delta_value' ? (a.delta_value ?? -Infinity) : a.value_usd;
      const bv = conSortCol === 'fund_name' ? b.fund_name : conSortCol === 'type' ? (b.put_call ?? 'Stock') : conSortCol === 'status' ? b.status : conSortCol === 'shares' ? b.shares : conSortCol === 'delta_shares' ? (b.delta_shares ?? -Infinity) : conSortCol === 'delta_value' ? (b.delta_value ?? -Infinity) : b.value_usd;
      const cmp = av < bv ? -1 : av > bv ? 1 : 0;
      return conSortDir === 'desc' ? -cmp : cmp;
    });
  });

  function thCls(col: string, active: string) { return `cursor-pointer select-none${active === col ? ' sort-active' : ''}`; }
  function ind(col: string, active: string, dir: 'asc' | 'desc') { return active === col ? (dir === 'asc' ? ' ↑' : ' ↓') : ''; }

  function statusColor(s: string) {
    return s === 'new' || s === 'increased' ? 'var(--positive)' : s === 'decreased' ? 'var(--negative)' : 'var(--ink-mute)';
  }
  function statusBg(s: string) {
    return s === 'new' ? 'rgba(34,197,94,0.15)' : s === 'increased' ? 'rgba(34,197,94,0.10)' : s === 'decreased' ? 'rgba(239,68,68,0.10)' : 'transparent';
  }
</script>

<div data-screen-label="Funds">
  <header class="flex flex-wrap items-end justify-between gap-3 mb-5">
    <div>
      <h1 class="text-[22px] font-bold tracking-tight">Funds · 13F tracking</h1>
      <div class="text-[11px] mt-0.5" style="color:var(--ink-mute)">EDGAR-sourced quarterly filings</div>
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <button class="btn" onclick={() => addOpen = true}>+ Add fund</button>
      <button class="btn" onclick={ingestAll} disabled={ingesting}>
        {ingesting ? `↻ Ingest all${dotsStr}` : '↻ Ingest all'}
      </button>
      <button class="btn" onclick={resolveCusips} disabled={resolving} title="Re-resolve previously-failed CUSIP→ticker lookups">
        {resolving ? `🔗 Resolve CUSIPs${dotsStr}` : '🔗 Resolve CUSIPs'}
      </button>
    </div>
  </header>

  {#if loading}
    <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">loading…</div>
  {:else if funds.length === 0}
    <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">no funds tracked yet — click Ingest all to backfill</div>
  {:else}
    {@const latestFiled = funds.reduce((best, f) => f.filed_lag_days != null && (best == null || f.filed_lag_days < best.filed_lag_days!) ? f : best, null as Fund | null)}
    {@const fundsWithData = funds.filter(f => f.holdings_count > 0).length}
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-6">
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Funds tracked</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{funds.length}</div>
        <div class="text-[10px] font-mono mt-0.5" style="color:var(--ink-mute)">{fundsWithData} with data</div>
      </div>
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Most recent filing</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{latestFiled ? `${latestFiled.filed_lag_days}d ago` : '—'}</div>
        <div class="text-[10px] font-mono mt-0.5 truncate" style="color:var(--ink-mute)">{latestFiled?.name ?? ''}</div>
      </div>
      <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
        <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Selected fund AUM</div>
        <div class="text-[20px] font-mono font-semibold mt-1">{portTotal > 1 ? fmtB(portTotal) : '—'}</div>
        <div class="text-[10px] font-mono mt-0.5 truncate" style="color:var(--ink-mute)">{selectedFund?.name ?? ''}</div>
      </div>
    </div>

    <div class="flex items-center gap-1 mb-5 overflow-x-auto -mx-3 px-3 sm:mx-0 sm:px-0" style="border-bottom:1px solid var(--rule)">
      {#each [['fund', 'By fund'], ['ticker', 'By ticker · cross-fund consensus'], ['overlap', 'Overlap matrix']] as [t, label]}
        <button onclick={() => tab = t as any} class="px-3 py-2 text-[12px] font-medium relative whitespace-nowrap flex-shrink-0"
          style="color:{tab === t ? 'var(--ink)' : 'var(--ink-mute)'};border-bottom:2px solid {tab === t ? 'var(--accent)' : 'transparent'};margin-bottom:-1px">{label}</button>
      {/each}
    </div>

    {#if tab === 'fund'}
      <div class="grid grid-cols-1 lg:grid-cols-[260px_1fr] gap-6">
        <aside>
          <div class="flex items-center justify-between mb-3">
            <h2 class="section-label">Funds <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {funds.length}</span></h2>
          </div>
          <div class="space-y-px">
            {#each funds as f}
              <div class="group flex items-center gap-1"
                style:background={f.cik === selectedCik ? 'var(--paper-2)' : 'transparent'}
                style:border={f.cik === selectedCik ? '1px solid var(--rule)' : '1px solid transparent'}
                style="border-radius:4px">
                <button onclick={() => selectFund(f.cik)}
                  class="flex-1 flex items-center gap-2 px-2 py-2 text-left text-[11px] rounded min-w-0">
                  <div class="flex-1 min-w-0">
                    <div class="font-semibold truncate" style:color={f.cik === selectedCik ? 'var(--ink)' : 'var(--ink-2)'}>{f.name}</div>
                    <div class="text-[9px] font-mono" style="color:var(--ink-mute)">{f.category ?? 'fund'}</div>
                  </div>
                </button>
                <button onclick={() => removeFund(f.cik, f.name)}
                  class="opacity-0 group-hover:opacity-100 px-1.5 py-1 text-[10px] transition-opacity"
                  style="color:var(--ink-mute)" title="Remove fund">×</button>
              </div>
            {/each}
          </div>
        </aside>

        <div>
          {#if !selectedFund}
            <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">select a fund</div>
          {:else}
            <div class="flex flex-wrap items-end justify-between gap-3 mb-4 pb-4" style="border-bottom:1px solid var(--rule)">
              <div>
                <div class="flex items-baseline gap-2">
                  <h2 class="text-[20px] font-bold">{selectedFund.name}</h2>
                  {#if selectedFund.category}<span class="chip">{selectedFund.category}</span>{/if}
                </div>
                <div class="text-[11px] mt-1 font-mono" style="color:var(--ink-mute)">
                  CIK {selectedFund.cik} · AUM {selectedFund.holdings_count > 0 ? fmtB(portTotal) : '—'} · {selectedFund.filed_lag_days != null ? `filed ${selectedFund.filed_lag_days}d ago` : selectedFund.holdings_count > 0 ? 'filing date unknown' : 'not yet ingested'}
                </div>
              </div>
              <div class="flex items-center gap-3">
                {#if diff && !('error' in diff)}
                  <div class="text-right">
                    <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Diff window</div>
                    <div class="text-[12px] font-mono">
                      {#if diff.old_quarter_url}
                        <a href={diff.old_quarter_url} target="_blank" rel="noopener" class="filing-link">{diff.old_quarter}</a>
                      {:else}{diff.old_quarter}{/if}
                      →
                      {#if diff.new_quarter_url}
                        <a href={diff.new_quarter_url} target="_blank" rel="noopener" class="filing-link">{diff.new_quarter}</a>
                      {:else}{diff.new_quarter}{/if}
                    </div>
                  </div>
                {/if}
                <!-- view toggle -->
                <div class="flex items-center" style="border:1px solid var(--rule);border-radius:4px;overflow:hidden">
                  {#each [['diff', 'Diff'], ['portfolio', 'Portfolio']] as [v, label]}
                    <button onclick={() => fundView = v as any}
                      class="px-3 py-1 text-[11px] font-medium"
                      style="background:{fundView === v ? 'var(--paper-3)' : 'transparent'};color:{fundView === v ? 'var(--ink)' : 'var(--ink-mute)'}">
                      {label}
                    </button>
                  {/each}
                </div>
                <!-- per-fund refresh -->
                <button class="btn" onclick={() => refreshFund(selectedFund!.cik)}
                  disabled={refreshingCik === selectedFund.cik}
                  title="Refresh this fund">
                  {refreshingCik === selectedFund.cik ? '…' : '↻'}
                </button>
              </div>
            </div>

            {#if topHoldings.length > 0}
              <div class="mb-6">
                <h3 class="section-label mb-3">Top holdings</h3>
                <div class="flex flex-wrap gap-1.5">
                  {#each topHoldings as t}
                    <a href="/?ticker={t}" class="px-2.5 py-1 text-[12px] font-mono font-bold rounded transition-colors hover:opacity-80"
                      style="background:var(--paper-2);border:1px solid var(--rule);color:var(--accent)">{t}</a>
                  {/each}
                </div>
              </div>
            {/if}

            {#if fundView === 'portfolio'}
              <!-- ── Portfolio view ── -->
              {#if selectedHoldings.length === 0}
                <div class="text-center py-8 text-[11px] italic" style="color:var(--ink-mute)">no holdings — ingest this fund first</div>
              {:else}
                <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <h3 class="section-label">Portfolio · {portfolioQuarter ?? diff?.new_quarter ?? '—'}</h3>
                  <div class="flex flex-wrap items-center gap-3">
                    {#if availableQuarters.length > 1}
                      <div class="flex items-center gap-1">
                        {#each [...availableQuarters].reverse() as q}
                          <button onclick={() => loadPortfolioQuarter(q)}
                            class="px-2 py-0.5 text-[10px] font-mono rounded"
                            style="background:{portfolioQuarter === q ? 'var(--accent-soft)' : 'var(--paper-2)'};color:{portfolioQuarter === q ? 'var(--accent)' : 'var(--ink-mute)'};border:1px solid {portfolioQuarter === q ? 'var(--accent)' : 'var(--rule)'}">
                            {q}
                          </button>
                        {/each}
                      </div>
                    {/if}
                    <span class="text-[11px] font-mono" style="color:var(--ink-mute)">
                      {quarterLoading ? 'loading…' : `${portfolioHoldings.length} positions · ${fmtB(portfolioTotal)}`}
                    </span>
                  </div>
                </div>
                <table class="dense-table">
                  <thead><tr>
                    <th>#</th>
                    <th class={thCls('ticker', portHoldSort)} onclick={() => togglePortHoldSort('ticker')}>Ticker{ind('ticker', portHoldSort, portHoldDir)}</th>
                    <th class={thCls('type', portHoldSort)} onclick={() => togglePortHoldSort('type')}>Type{ind('type', portHoldSort, portHoldDir)}</th>
                    <th class="right {thCls('shares', portHoldSort)}" onclick={() => togglePortHoldSort('shares')}>Shares{ind('shares', portHoldSort, portHoldDir)}</th>
                    <th class="right {thCls('value_usd', portHoldSort)}" onclick={() => togglePortHoldSort('value_usd')}>Value{ind('value_usd', portHoldSort, portHoldDir)}</th>
                    <th class="right {thCls('pct', portHoldSort)}" onclick={() => togglePortHoldSort('pct')}>% Port{ind('pct', portHoldSort, portHoldDir)}</th>
                    {#if portfolioQuarter === diff?.new_quarter}<th class="right">Change</th>{/if}
                  </tr></thead>
                  <tbody>
                    {#each sortedPortfolio as h, i}
                      {@const pct = (h.value_usd / portfolioTotal) * 100}
                      {@const putCall = h.cusip.includes(':') ? h.cusip.split(':')[1] : null}
                      <tr>
                        <td class="font-mono" style="color:var(--ink-mute)">{i + 1}</td>
                        <td class="font-mono font-bold">
                          <a href="/?ticker={h.ticker ?? h.name}" class="hover:underline" style="color:var(--accent)">{h.ticker ?? '—'}</a>
                          <div class="text-[10px]" style="color:var(--ink-mute)">{h.name}</div>
                        </td>
                        <td>
                          {#if putCall}
                            <span class="px-1.5 py-0.5 text-[10px] font-mono font-bold rounded"
                              style="background:{putCall === 'Put' ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)'};color:{putCall === 'Put' ? 'var(--negative)' : 'var(--positive)'}">
                              {putCall}
                            </span>
                          {:else}
                            <span class="text-[10px] font-mono" style="color:var(--ink-mute)">Stock</span>
                          {/if}
                        </td>
                        <td class="right num">{fmtShares(h.shares)}</td>
                        <td class="right num">{fmtB(h.value_usd)}</td>
                        <td class="right">
                          <div class="flex items-center justify-end gap-1.5">
                            <div class="h-1" style="width:{Math.min(pct * 2, 60)}px;background:var(--accent);opacity:0.6;border-radius:1px"></div>
                            <span class="font-mono text-[11px]">{pct.toFixed(1)}%</span>
                          </div>
                        </td>
                        {#if portfolioQuarter === diff?.new_quarter}
                          {@const chg = diffLookup.get(h.cusip)}
                          <td class="right">
                            {#if chg}
                              {@const isNew = chg.kind === 'new'}
                              {@const isUp  = chg.kind === 'increased'}
                              {@const color = isNew ? 'var(--positive)' : isUp ? 'var(--positive)' : 'var(--negative)'}
                              <span class="font-mono text-[11px] font-semibold" style="color:{color}">
                                {isNew ? 'New' : (isUp ? '+' : '') + chg.deltaPct.toFixed(0) + '%'}
                              </span>
                              <span class="font-mono text-[10px]" style="color:var(--ink-mute)">
                                [{isUp || isNew ? '+' : ''}{fmtShares(chg.deltaShares)}]
                              </span>
                            {:else}
                              <span style="color:var(--ink-mute)">—</span>
                            {/if}
                          </td>
                        {/if}
                      </tr>
                    {/each}
                    {#if quarterLoading}
                      <tr><td colspan="7" class="text-center py-4 text-[11px]" style="color:var(--ink-mute)">loading…</td></tr>
                    {/if}
                  </tbody>
                </table>
              {/if}

            {:else}
              <!-- ── Diff view ── -->
              {#if !diff}
                <div class="text-center py-8 text-[11px]" style="color:var(--ink-mute)">loading diff…</div>
              {:else if diff.error}
                <div class="text-center py-8 text-[11px] italic" style="color:var(--ink-mute)">{diff.error}</div>
              {:else}
                <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  {#each [
                    { title: 'Added (new positions)', color: 'var(--positive)', rows: diff.added, mode: 'new' as const },
                    { title: 'Exited (zeroed out)',   color: 'var(--negative)', rows: diff.exited, mode: 'out' as const },
                    { title: 'Increased',             color: 'var(--positive)', rows: diff.increased, mode: 'delta' as const },
                    { title: 'Decreased',             color: 'var(--negative)', rows: diff.decreased, mode: 'delta' as const }
                  ] as panel, pi}
                    {@const sharesKey = panel.mode === 'delta' ? 'delta_shares' : panel.mode === 'new' ? 'new_shares' : 'old_shares'}
                    {@const valueKey = panel.mode === 'delta' ? 'delta_value' : panel.mode === 'new' ? 'new_value' : 'old_value'}
                    {@const sortedDiffRows = [...panel.rows].sort((a, b) => {
                      const col = diffSortCols[pi];
                      const getV = (r: typeof a) => col === 'ticker' ? (r.ticker ?? '') : col === 'type' ? (r.cusip.includes(':') ? r.cusip.split(':')[1] : 'Stock') : col === 'shares' ? ((r as any)[sharesKey] ?? 0) : ((r as any)[valueKey] ?? 0);
                      const cmp = getV(a) < getV(b) ? -1 : getV(a) > getV(b) ? 1 : 0;
                      return diffSortDirs[pi] === 'desc' ? -cmp : cmp;
                    })}
                    <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule);border-top:2px solid {panel.color}">
                      <div class="flex items-baseline justify-between mb-2">
                        <h3 class="text-[10px] font-mono uppercase tracking-wider font-bold" style="color:{panel.color}">{panel.title}</h3>
                        <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{panel.rows.length}</span>
                      </div>
                      <table class="dense-table">
                        <thead><tr>
                          <th class={thCls('ticker', diffSortCols[pi])} onclick={() => toggleDiffSort(pi, 'ticker')}>Ticker{ind('ticker', diffSortCols[pi], diffSortDirs[pi])}</th>
                          <th class={thCls('type', diffSortCols[pi])} onclick={() => toggleDiffSort(pi, 'type')}>Type{ind('type', diffSortCols[pi], diffSortDirs[pi])}</th>
                          <th class="right {thCls('shares', diffSortCols[pi])}" onclick={() => toggleDiffSort(pi, 'shares')}>{panel.mode === 'delta' ? 'Δ shares' : 'Shares'}{ind('shares', diffSortCols[pi], diffSortDirs[pi])}</th>
                          <th class="right {thCls(valueKey, diffSortCols[pi])}" onclick={() => toggleDiffSort(pi, valueKey)}>{panel.mode === 'delta' ? 'Δ value' : 'Value'}{ind(valueKey, diffSortCols[pi], diffSortDirs[pi])}</th>
                        </tr></thead>
                        <tbody>
                          {#each sortedDiffRows as r}
                            {@const sharesShown = panel.mode === 'delta' ? r.delta_shares : (panel.mode === 'new' ? r.new_shares : r.old_shares)}
                            {@const valueShown = panel.mode === 'delta' ? r.delta_value : (panel.mode === 'new' ? r.new_value : r.old_value)}
                            {@const putCall = r.cusip.includes(':') ? r.cusip.split(':')[1] : null}
                            <tr>
                              <td class="font-mono font-bold">
                                <a href="/?ticker={r.ticker ?? r.name}" class="hover:underline" style="color:var(--accent)">{r.ticker ?? '—'}</a>
                                <div class="text-[10px]" style="color:var(--ink-mute)">{r.name}</div>
                              </td>
                              <td>
                                {#if putCall}
                                  <span class="px-1.5 py-0.5 text-[10px] font-mono font-bold rounded"
                                    style="background:{putCall === 'Put' ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)'};color:{putCall === 'Put' ? 'var(--negative)' : 'var(--positive)'}">
                                    {putCall}
                                  </span>
                                {:else}
                                  <span class="text-[10px] font-mono" style="color:var(--ink-mute)">Stock</span>
                                {/if}
                              </td>
                              <td class="right num" style:color={sharesShown >= 0 ? 'var(--ink)' : 'var(--negative)'}>
                                {sharesShown >= 0 && panel.mode === 'delta' ? '+' : ''}{fmtShares(sharesShown)}
                              </td>
                              <td class="right num" style:color={valueShown >= 0 ? 'var(--positive)' : 'var(--negative)'}>
                                {valueShown >= 0 && panel.mode === 'delta' ? '+' : ''}{fmtB(Math.abs(valueShown))}
                              </td>
                            </tr>
                          {/each}
                          {#if panel.rows.length === 0}
                            <tr><td colspan="4" class="text-center italic py-2" style="color:var(--ink-mute)">none</td></tr>
                          {/if}
                        </tbody>
                      </table>
                    </div>
                  {/each}
                </div>

                <div class="mt-6">
                  <h3 class="section-label mb-3">Net dollar flow · this Q</h3>
                  <FlowBars rows={[
                    ...diff.added.map(r => ({ name: `${r.ticker ?? r.name} · NEW`, value: r.new_value / 1_000_000 })),
                    ...diff.increased.map(r => ({ name: `${r.ticker ?? r.name} · +`, value: r.delta_value / 1_000_000 })),
                    ...diff.decreased.map(r => ({ name: `${r.ticker ?? r.name} · −`, value: r.delta_value / 1_000_000 })),
                    ...diff.exited.map(r => ({ name: `${r.ticker ?? r.name} · OUT`, value: -r.old_value / 1_000_000 }))
                  ].sort((a, b) => Math.abs(b.value) - Math.abs(a.value)).slice(0, 20)} valueKey="value" labelKey="name" />
                </div>
              {/if}
            {/if}
          {/if}
        </div>
      </div>

    {:else if tab === 'ticker'}
      <div>
        <!-- ── Top tickers strip ── -->
        <div class="mb-5">
          <div class="flex items-center justify-between mb-2">
            <h3 class="section-label">Most-held tickers · latest Q filings</h3>
            {#if topTickers.length > 0}
              <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{topTickers[0].quarter}</span>
            {/if}
          </div>
          {#if topTickersLoading}
            <div class="text-[11px]" style="color:var(--ink-mute)">loading…</div>
          {:else if topTickers.length > 0}
            <div class="flex flex-wrap gap-1.5">
              {#each topTickers as t}
                <button onclick={() => { tickerInput = t.ticker; void loadConsensus(); }}
                  class="flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-mono font-bold rounded transition-colors hover:opacity-80"
                  style="background:var(--paper-2);border:1px solid var(--rule);color:var(--accent)">
                  {t.ticker}
                  <span class="px-1 py-0 text-[9px] rounded font-medium"
                    style="background:var(--accent-soft);color:var(--accent)">{t.fund_count}</span>
                </button>
              {/each}
            </div>
          {/if}
        </div>

        <!-- ── Consensus search ── -->
        <div class="flex flex-wrap items-center gap-3 mb-5 pb-4" style="border-bottom:1px solid var(--rule);border-top:1px solid var(--rule);padding-top:16px">
          <div class="flex items-center gap-2">
            <span class="text-[10px] font-mono uppercase" style="color:var(--ink-mute)">Ticker</span>
            <input type="text" bind:value={tickerInput} onkeydown={(e) => e.key === 'Enter' && loadConsensus()} class="input !py-1 !w-24 !font-mono !font-bold !text-[16px]" />
            <button class="btn" onclick={loadConsensus} disabled={consensusLoading}>{consensusLoading ? '…' : 'Go'}</button>
          </div>
          {#if consensus}
            <div class="ml-6 text-[11px] font-mono" style="color:var(--ink-mute)">
              {consensus.quarter ?? '—'} · {consensus.holders.length} holder{consensus.holders.length === 1 ? '' : 's'}
            </div>
          {/if}
        </div>

        {#if consensusLoading}
          <div class="text-center py-8 text-[11px]" style="color:var(--ink-mute)">loading…</div>
        {:else if consensus && consensus.holders.length}
          <table class="dense-table">
            <thead><tr>
              <th class={thCls('fund_name', conSortCol)} onclick={() => toggleConSort('fund_name')}>Fund{ind('fund_name', conSortCol, conSortDir)}</th>
              <th class={thCls('type', conSortCol)} onclick={() => toggleConSort('type')}>Type{ind('type', conSortCol, conSortDir)}</th>
              <th class={thCls('status', conSortCol)} onclick={() => toggleConSort('status')}>Status{ind('status', conSortCol, conSortDir)}</th>
              <th class="right {thCls('shares', conSortCol)}" onclick={() => toggleConSort('shares')}>Shares{ind('shares', conSortCol, conSortDir)}</th>
              <th class="right {thCls('value_usd', conSortCol)}" onclick={() => toggleConSort('value_usd')}>Value{ind('value_usd', conSortCol, conSortDir)}</th>
              <th class="right {thCls('delta_shares', conSortCol)}" onclick={() => toggleConSort('delta_shares')}>Δ Shares{ind('delta_shares', conSortCol, conSortDir)}</th>
              <th class="right {thCls('delta_value', conSortCol)}" onclick={() => toggleConSort('delta_value')}>Δ Value{ind('delta_value', conSortCol, conSortDir)}</th>
            </tr></thead>
            <tbody>
              {#each sortedHolders as h}
                <tr>
                  <td class="font-medium">{h.fund_name}</td>
                  <td>
                    {#if h.put_call}
                      <span class="px-1.5 py-0.5 text-[10px] font-mono font-bold rounded"
                        style="background:{h.put_call === 'Put' ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)'};color:{h.put_call === 'Put' ? 'var(--negative)' : 'var(--positive)'}">
                        {h.put_call}
                      </span>
                    {:else}
                      <span class="text-[10px] font-mono" style="color:var(--ink-mute)">Stock</span>
                    {/if}
                  </td>
                  <td>
                    <span class="px-1.5 py-0.5 text-[9px] font-mono font-semibold uppercase rounded"
                      style="background:{statusBg(h.status)};color:{statusColor(h.status)}">
                      {h.status}
                    </span>
                  </td>
                  <td class="right num">{fmtShares(h.shares)}</td>
                  <td class="right num">{fmtM(h.value_usd)}</td>
                  <td class="right num" style:color={h.delta_shares == null ? 'var(--ink-mute)' : h.delta_shares >= 0 ? 'var(--positive)' : 'var(--negative)'}>
                    {#if h.delta_shares != null}
                      {h.delta_shares >= 0 ? '+' : ''}{fmtShares(h.delta_shares)}
                    {:else}
                      <span style="color:var(--ink-mute)">—</span>
                    {/if}
                  </td>
                  <td class="right num" style:color={h.delta_value == null ? 'var(--ink-mute)' : h.delta_value >= 0 ? 'var(--positive)' : 'var(--negative)'}>
                    {#if h.delta_value != null}
                      {h.delta_value >= 0 ? '+' : ''}{fmtB(Math.abs(h.delta_value))}
                    {:else}
                      <span style="color:var(--ink-mute)">—</span>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
          <div class="mt-6">
            <h3 class="section-label mb-3">Position size across funds · $value</h3>
            <FlowBars rows={consensus.holders.map(h => ({ name: h.fund_name, value: h.value_usd / 1_000_000 }))}
              valueKey="value" labelKey="name" color="var(--accent)" />
          </div>
        {:else if consensus}
          <div class="text-center py-8 text-[11px] italic" style="color:var(--ink-mute)">no funds in our universe hold {consensus.ticker}</div>
        {/if}
      </div>

    {:else}
      <!-- overlap -->
      <div>
        <div class="mb-5">
          <h2 class="text-[14px] font-semibold">Cross-fund overlap (directional)</h2>
          <div class="text-[11px] mt-0.5" style="color:var(--ink-mute)">
            cell [i,j] = % of <span class="font-mono">i</span>'s holdings (by CUSIP) also held by <span class="font-mono">j</span>
          </div>
        </div>

        {#if overlapLoading}
          <div class="text-center py-8 text-[11px]" style="color:var(--ink-mute)">loading holdings…</div>
        {:else if overlap}
          <div class="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
            <div class="p-4 scroll-x-mobile" style="background:var(--paper-2);border:1px solid var(--rule)">
              <OverlapMatrix labels={overlap.labels} matrix={overlap.matrix} cellSize={38} />
            </div>

            <div class="space-y-5">
              <div>
                <h3 class="section-label mb-3">Most-correlated pairs</h3>
                <div class="space-y-1.5">
                  {#each overlap.pairs.slice(0, 6) as p}
                    <button onmouseenter={() => hoveredPair = p}
                      class="w-full text-left p-2"
                      style="background:{hoveredPair === p ? 'rgba(79,140,255,0.08)' : 'var(--paper-2)'};border:1px solid {hoveredPair === p ? 'var(--accent)' : 'var(--rule)'}">
                      <div class="flex items-baseline justify-between">
                        <span class="text-[11px] font-medium">
                          {overlap.fullNames[p.a].split(' ')[0]} <span style="color:var(--ink-mute)">×</span> {overlap.fullNames[p.b].split(' ')[0]}
                        </span>
                        <span class="font-mono text-[12px] font-semibold" style="color:var(--accent)">{p.avg.toFixed(0)}%</span>
                      </div>
                      <div class="text-[9px] font-mono mt-1" style="color:var(--ink-mute)">
                        {p.shared.length} shared
                      </div>
                    </button>
                  {/each}
                </div>
              </div>

              {#if hoveredPair}
                <div class="p-3" style="background:var(--paper-2);border:1px solid var(--accent);border-top:2px solid var(--accent)">
                  <div class="text-[9px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Shared names</div>
                  <div class="text-[12px] font-medium mb-2">{overlap.fullNames[hoveredPair.a]} <span style="color:var(--ink-mute)">∩</span> {overlap.fullNames[hoveredPair.b]}</div>
                  <div class="flex flex-wrap gap-1">
                    {#each hoveredPair.shared as t}
                      <span class="px-1.5 py-0.5 text-[10px] font-mono font-bold rounded" style="background:var(--accent-soft);color:var(--accent)">{t.ticker ?? t.name.slice(0, 6)}</span>
                    {/each}
                  </div>
                </div>
              {/if}
            </div>
          </div>

          {#if overlap.crowded.length > 0}
            <div class="mt-7">
              <h3 class="section-label mb-3">Most-crowded tickers · held by N funds</h3>
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {#each overlap.crowded as t}
                  <a href="/?ticker={t.ticker}" class="flex items-center gap-3 px-3 py-2"
                    style="background:var(--paper-2);border:1px solid var(--rule)">
                    <span class="font-mono font-bold text-[14px]" style="color:var(--accent)">{t.ticker}</span>
                    <div class="flex-1">
                      <div class="flex gap-1 mb-1">
                        {#each Array.from({ length: funds.length }) as _, i}
                          <span class="flex-1 h-1.5" style="background:{i < t.funds.length ? 'var(--accent)' : 'var(--paper-3)'}"></span>
                        {/each}
                      </div>
                      <div class="text-[9px] font-mono" style="color:var(--ink-mute)">
                        {t.funds.length} / {funds.length} · {t.funds.slice(0, 3).join(', ')}{t.funds.length > 3 ? '…' : ''}
                      </div>
                    </div>
                  </a>
                {/each}
              </div>
            </div>
          {/if}
        {/if}
      </div>
    {/if}

    {#if resolveResult}
      <div class="mt-4 text-[11px] font-mono" style="color:var(--positive)">
        CUSIP resolve: {resolveResult.retried} retried · {resolveResult.resolved} resolved · {resolveResult.updated_holdings} holdings updated
      </div>
    {/if}
    {#if error}<div class="mt-4 text-xs" style="color:var(--negative)">{error}</div>{/if}
  {/if}
</div>

{#if addOpen}
  <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
  <div class="fixed inset-0 z-50 flex items-center justify-center" onclick={(e) => { if (e.target === e.currentTarget) addOpen = false; }}
    style="background:rgba(0,0,0,0.6)">
    <div class="p-6 w-full max-w-[380px] mx-4" style="background:var(--paper-1);border:1px solid var(--rule)">
      <div class="flex items-center justify-between mb-5">
        <h2 class="text-[15px] font-bold">Add fund by CIK</h2>
        <button onclick={() => addOpen = false} class="text-[16px]" style="color:var(--ink-mute)">×</button>
      </div>

      <div class="space-y-3">
        <div>
          <label class="text-[10px] font-mono uppercase tracking-wider block mb-1" style="color:var(--ink-mute)">EDGAR CIK</label>
          <div class="flex gap-2">
            <input type="text" bind:value={addCik} placeholder="e.g. 0001697748"
              onkeydown={(e) => e.key === 'Enter' && lookupCik()}
              class="input flex-1 font-mono" />
            <button class="btn" onclick={lookupCik} disabled={addLooking || !addCik.trim()}>
              {addLooking ? '…' : 'Lookup'}
            </button>
          </div>
        </div>

        <div>
          <label class="text-[10px] font-mono uppercase tracking-wider block mb-1" style="color:var(--ink-mute)">Name</label>
          <input type="text" bind:value={addName} placeholder="Auto-filled from EDGAR" class="input w-full" />
        </div>

        <div>
          <label class="text-[10px] font-mono uppercase tracking-wider block mb-1" style="color:var(--ink-mute)">Category <span style="color:var(--ink-mute)">(optional)</span></label>
          <input type="text" bind:value={addCategory} placeholder="e.g. ai-tech, macro, value" class="input w-full" />
        </div>
      </div>

      <div class="flex justify-end gap-2 mt-5">
        <button class="btn" onclick={() => addOpen = false}>Cancel</button>
        <button class="btn btn-accent" onclick={submitAddFund}
          disabled={addSaving || !addCik.trim()}>
          {addSaving ? 'Adding…' : 'Add fund'}
        </button>
      </div>
    </div>
  </div>
{/if}


<style>
  .filing-link {
    color: inherit;
    text-decoration: underline;
    text-decoration-style: dotted;
    text-underline-offset: 2px;
    opacity: 0.8;
  }
  .filing-link:hover {
    opacity: 1;
    text-decoration-style: solid;
  }
</style>
