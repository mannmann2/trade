<script lang="ts">
  import { onMount } from 'svelte';
  import { t212 } from '$lib/api';
  import { fmtPct } from '$lib/fmt';
  import type { T212Account, T212Position, T212Order } from '$lib/types';
  import OrderDrawer from '$lib/portfolio/OrderDrawer.svelte';

  let drawerTicker = $state<string | null>(null);

  let account = $state<T212Account | null>(null);
  let positions = $state<T212Position[]>([]);
  let openOrders = $state<T212Order[]>([]);
  let history = $state<T212Order[]>([]);
  let loading = $state(true);
  let error = $state('');
  let lastSync = $state<Date | null>(null);

  const fmtGBP = (v: number) => '£' + v.toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function fmtCcy(price: number, currency: string): string {
    if (currency === 'GBX') return price.toLocaleString('en-GB', { maximumFractionDigits: 0 }) + 'p';
    if (currency === 'USD') return '$' + price.toFixed(2);
    if (currency === 'GBP') return '£' + price.toFixed(2);
    if (currency === 'EUR') return '€' + price.toFixed(2);
    return price.toFixed(2) + ' ' + currency;
  }

  function fmtErr(e: any): string {
    const d = e?.body?.detail;
    if (d && typeof d === 'object') {
      const src = d.source ? `[${d.source} ${d.upstream_status ?? ''}] ` : '';
      const body = typeof d.body === 'string' ? d.body : JSON.stringify(d.body);
      return `${src}${body}`.trim();
    }
    return d ?? String(e?.message ?? e);
  }

  onMount(() => { void refresh(); });

  async function refresh() {
    loading = true; error = '';
    const errs: string[] = [];
    const [a, p, o, h] = await Promise.all([
      t212.account().catch((e) => { errs.push(`account: ${fmtErr(e)}`); return null; }),
      t212.positions().catch((e) => { errs.push(`positions: ${fmtErr(e)}`); return [] as T212Position[]; }),
      t212.orders().catch((e) => { errs.push(`orders: ${fmtErr(e)}`); return [] as T212Order[]; }),
      t212.orderHistory().catch((e) => { errs.push(`history: ${fmtErr(e)}`); return [] as T212Order[]; })
    ]);
    account = a;
    positions = p;
    openOrders = o;
    history = h;
    lastSync = new Date();
    error = errs.join('  ·  ');
    loading = false;
  }

  async function cancelOrder(id: string) {
    try { await t212.cancel(id); await refresh(); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
  }

  // Portfolio aggregates in GBP
  let totalPnl    = $derived(positions.reduce((s, p) => s + p.ppl, 0));
  let totalCost   = $derived(positions.reduce((s, p) => s + p.costGbp, 0));
  let totalMktVal = $derived(positions.reduce((s, p) => s + p.valueGbp, 0));
  let equity      = $derived(account?.total ?? totalMktVal);
  let cash        = $derived(account?.free ?? 0);

  function displayTicker(t212Ticker: string): string { return t212Ticker.split('_')[0]; }
  function pnlPct(p: T212Position): number { return p.costGbp > 0 ? (p.ppl / p.costGbp) * 100 : 0; }
  function weightPct(p: T212Position): number { return totalMktVal > 0 ? (p.valueGbp / totalMktVal) * 100 : 0; }
  function sideOf(o: T212Order): 'buy' | 'sell' { return (o.quantity ?? 0) >= 0 ? 'buy' : 'sell'; }

  function posVal(col: string, p: T212Position): string | number {
    switch (col) {
      case 'ticker':  return displayTicker(p.ticker);
      case 'qty':     return p.quantity;
      case 'avg':     return p.averagePrice;
      case 'last':    return p.currentPrice;
      case 'value':   return p.valueGbp;
      case 'pnl':     return p.ppl;
      case 'pnlPct':  return pnlPct(p);
      case 'fx':      return p.fxPpl ?? 0;
      default:        return weightPct(p);
    }
  }

  // Sort state
  let posSort    = $state('weight');
  let posSortDir = $state<'asc' | 'desc'>('desc');
  let ordSort    = $state('ticker');
  let ordSortDir = $state<'asc' | 'desc'>('asc');
  let histSort    = $state('when');
  let histSortDir = $state<'asc' | 'desc'>('desc');

  function toggle(col: string, active: string, dir: 'asc' | 'desc'): ['asc' | 'desc', string] {
    if (active === col) return [dir === 'asc' ? 'desc' : 'asc', col];
    return ['desc', col];
  }

  function cmp<T>(a: T, b: T, dir: 'asc' | 'desc'): number {
    const c = a < b ? -1 : a > b ? 1 : 0;
    return dir === 'desc' ? -c : c;
  }

  let sortedPositions = $derived.by(() =>
    [...positions].sort((a, b) => cmp(posVal(posSort, a), posVal(posSort, b), posSortDir))
  );
  let sortedOpenOrders = $derived.by(() => [...openOrders].sort((a, b) => {
    const v = (o: T212Order) => ordSort === 'side' ? sideOf(o) : ordSort === 'qty' ? Math.abs(o.quantity ?? 0) : ordSort === 'status' ? (o.status ?? '') : (o.ticker ?? '');
    return cmp(v(a), v(b), ordSortDir);
  }));
  let sortedHistory = $derived.by(() => [...history].sort((a, b) => {
    const v = (o: T212Order) => histSort === 'when' ? (o.created_at ?? '') : histSort === 'side' ? sideOf(o) : histSort === 'qty' ? Math.abs(o.quantity ?? 0) : histSort === 'status' ? (o.status ?? '') : (o.ticker ?? '');
    return cmp(v(a), v(b), histSortDir);
  }));

  function thCls(col: string, active: string) { return `cursor-pointer select-none${active === col ? ' sort-active' : ''}`; }
  function ind(col: string, active: string, dir: 'asc' | 'desc') { return active === col ? (dir === 'asc' ? ' ↑' : ' ↓') : ''; }
</script>

<div data-screen-label="Portfolio">
  <header class="flex flex-wrap items-end justify-between gap-3 mb-5">
    <div>
      <h1 class="text-[22px] font-bold tracking-tight">Portfolio</h1>
      <div class="text-[11px] mt-0.5 flex items-center gap-2" style="color:var(--ink-mute)">
        <span>Trading 212 · live</span>
        {#if lastSync}<span>·</span><span>synced {lastSync.toLocaleTimeString()}</span>{/if}
        <button class="btn" style="padding:1px 6px;font-size:10px" onclick={refresh} disabled={loading}>{loading ? '…' : '↻'}</button>
      </div>
    </div>
    <button onclick={() => drawerTicker = ''} class="btn btn-accent" style="background:var(--accent-soft)">▢ Place order</button>
  </header>

  {#if loading && !account}
    <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">loading…</div>
  {:else}
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
      {#each [
        { lbl: 'Equity',        val: fmtGBP(equity),    sub: 'live' },
        { lbl: 'Cash',          val: fmtGBP(cash),       sub: equity > 0 ? `${(cash / equity * 100).toFixed(1)}% of book` : '' },
        { lbl: 'Unrealized PnL',val: fmtGBP(totalPnl),  sub: totalCost > 0 ? fmtPct(totalPnl / totalCost * 100) : '', color: totalPnl >= 0 ? 'var(--positive)' : 'var(--negative)' },
        { lbl: 'Positions',     val: String(positions.length), sub: openOrders.length + ' open orders' }
      ] as s}
        <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
          <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">{s.lbl}</div>
          <div class="text-[22px] font-mono font-semibold mt-1" style="color:{s.color ?? 'var(--ink)'}">{s.val}</div>
          <div class="text-[10px] font-mono mt-0.5" style="color:{s.color ?? 'var(--ink-mute)'}">{s.sub}</div>
        </div>
      {/each}
    </div>

    <section class="mb-6">
      <div class="flex items-baseline justify-between mb-3">
        <h2 class="section-label">Positions <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {positions.length}</span></h2>
        <span class="text-[10px] font-mono" style="color:var(--ink-mute)">tap row to trade</span>
      </div>
      <table class="dense-table">
        <thead><tr>
          <th class={thCls('ticker', posSort)} onclick={() => [posSortDir, posSort] = toggle('ticker', posSort, posSortDir)}>Ticker{ind('ticker', posSort, posSortDir)}</th>
          <th class="right {thCls('qty', posSort)}"    onclick={() => [posSortDir, posSort] = toggle('qty',    posSort, posSortDir)}>Qty{ind('qty', posSort, posSortDir)}</th>
          <th class="right {thCls('avg', posSort)}"    onclick={() => [posSortDir, posSort] = toggle('avg',    posSort, posSortDir)}>Avg{ind('avg', posSort, posSortDir)}</th>
          <th class="right {thCls('last', posSort)}"   onclick={() => [posSortDir, posSort] = toggle('last',   posSort, posSortDir)}>Last{ind('last', posSort, posSortDir)}</th>
          <th class="right {thCls('value', posSort)}"  onclick={() => [posSortDir, posSort] = toggle('value',  posSort, posSortDir)}>Value (£){ind('value', posSort, posSortDir)}</th>
          <th class="right {thCls('pnl', posSort)}"    onclick={() => [posSortDir, posSort] = toggle('pnl',    posSort, posSortDir)}>PnL (£){ind('pnl', posSort, posSortDir)}</th>
          <th class="right {thCls('pnlPct', posSort)}" onclick={() => [posSortDir, posSort] = toggle('pnlPct', posSort, posSortDir)}>PnL %{ind('pnlPct', posSort, posSortDir)}</th>
          <th class="right {thCls('fx', posSort)}"     onclick={() => [posSortDir, posSort] = toggle('fx',     posSort, posSortDir)}>FX (£){ind('fx', posSort, posSortDir)}</th>
          <th class="right {thCls('weight', posSort)}" onclick={() => [posSortDir, posSort] = toggle('weight', posSort, posSortDir)}>Weight{ind('weight', posSort, posSortDir)}</th>
          <th></th>
        </tr></thead>
        <tbody>
          {#each sortedPositions as p}
            {@const pct = pnlPct(p)}
            {@const wgt = weightPct(p)}
            <tr class="cursor-pointer" onclick={() => drawerTicker = displayTicker(p.ticker)}>
              <td class="font-mono font-bold" style="color:var(--accent)">
                {displayTicker(p.ticker)}
                {#if p.name}<div class="text-[9px] font-normal" style="color:var(--ink-mute)">{p.name}</div>{/if}
              </td>
              <td class="right num">{p.quantity}</td>
              <td class="right num">{fmtCcy(p.averagePrice, p.currency)}</td>
              <td class="right num">{fmtCcy(p.currentPrice, p.currency)}</td>
              <td class="right num">{fmtGBP(p.valueGbp)}</td>
              <td class="right num {p.ppl >= 0 ? 'up' : 'down'}">{fmtGBP(p.ppl)}</td>
              <td class="right num {pct >= 0 ? 'up' : 'down'}">{fmtPct(pct)}</td>
              <td class="right num">
                {#if p.fxPpl != null}
                  <span class={p.fxPpl >= 0 ? 'up' : 'down'}>{fmtGBP(p.fxPpl)}</span>
                {:else}
                  <span style="color:var(--ink-mute)">—</span>
                {/if}
              </td>
              <td class="right num mute">
                <span class="inline-block h-1 align-middle mr-1.5" style="width:{Math.min(wgt * 1.5, 80)}px;background:var(--accent);opacity:0.4"></span>
                {wgt.toFixed(2)}%
              </td>
              <td class="right"><span class="text-[10px]" style="color:var(--ink-mute)">→</span></td>
            </tr>
          {/each}
          {#if positions.length === 0}
            <tr><td colspan="10" class="text-center italic py-6" style="color:var(--ink-mute)">no positions</td></tr>
          {/if}
        </tbody>
      </table>
    </section>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <section>
        <h2 class="section-label mb-3">Open orders <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {openOrders.length}</span></h2>
        <table class="dense-table">
          <thead><tr>
            <th class={thCls('ticker', ordSort)} onclick={() => [ordSortDir, ordSort] = toggle('ticker', ordSort, ordSortDir)}>Ticker{ind('ticker', ordSort, ordSortDir)}</th>
            <th class={thCls('side', ordSort)}   onclick={() => [ordSortDir, ordSort] = toggle('side',   ordSort, ordSortDir)}>Side{ind('side', ordSort, ordSortDir)}</th>
            <th class="right {thCls('qty', ordSort)}"    onclick={() => [ordSortDir, ordSort] = toggle('qty',    ordSort, ordSortDir)}>Qty{ind('qty', ordSort, ordSortDir)}</th>
            <th class={thCls('status', ordSort)} onclick={() => [ordSortDir, ordSort] = toggle('status', ordSort, ordSortDir)}>Status{ind('status', ordSort, ordSortDir)}</th>
            <th></th>
          </tr></thead>
          <tbody>
            {#each sortedOpenOrders as o}
              <tr>
                <td class="font-mono font-bold" style="color:var(--accent)">{displayTicker(o.ticker ?? '')}</td>
                <td><span class={sideOf(o) === 'buy' ? 'up' : 'down'}>{sideOf(o)}</span></td>
                <td class="right num">{Math.abs(o.quantity ?? 0)}</td>
                <td><span class="chip chip-warning">{o.status ?? '—'}</span></td>
                <td><button class="btn btn-danger" style="padding:0 6px;font-size:10px" onclick={() => o.id && cancelOrder(String(o.id))}>cancel</button></td>
              </tr>
            {/each}
            {#if openOrders.length === 0}
              <tr><td colspan="5" class="text-center italic py-4" style="color:var(--ink-mute)">no open orders</td></tr>
            {/if}
          </tbody>
        </table>
      </section>

      <section>
        <h2 class="section-label mb-3">Recent order history <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {history.length}</span></h2>
        <table class="dense-table">
          <thead><tr>
            <th class={thCls('when', histSort)}   onclick={() => [histSortDir, histSort] = toggle('when',   histSort, histSortDir)}>When{ind('when', histSort, histSortDir)}</th>
            <th class={thCls('ticker', histSort)} onclick={() => [histSortDir, histSort] = toggle('ticker', histSort, histSortDir)}>Ticker{ind('ticker', histSort, histSortDir)}</th>
            <th class={thCls('side', histSort)}   onclick={() => [histSortDir, histSort] = toggle('side',   histSort, histSortDir)}>Side{ind('side', histSort, histSortDir)}</th>
            <th class="right {thCls('qty', histSort)}"    onclick={() => [histSortDir, histSort] = toggle('qty',    histSort, histSortDir)}>Qty{ind('qty', histSort, histSortDir)}</th>
            <th class={thCls('status', histSort)} onclick={() => [histSortDir, histSort] = toggle('status', histSort, histSortDir)}>Status{ind('status', histSort, histSortDir)}</th>
          </tr></thead>
          <tbody>
            {#each sortedHistory as o}
              <tr>
                <td class="font-mono mute">{(o.created_at ?? '').slice(5, 16).replace('T', ' ')}</td>
                <td class="font-mono font-bold" style="color:var(--accent)">{displayTicker(o.ticker ?? '')}</td>
                <td><span class={sideOf(o) === 'buy' ? 'up' : 'down'}>{sideOf(o)}</span></td>
                <td class="right num">{Math.abs(o.quantity ?? 0)}</td>
                <td><span class="chip {o.status === 'filled' ? 'chip-positive' : o.status === 'rejected' ? 'chip-negative' : ''}">{o.status ?? '—'}</span></td>
              </tr>
            {/each}
            {#if history.length === 0}
              <tr><td colspan="5" class="text-center italic py-4" style="color:var(--ink-mute)">no order history</td></tr>
            {/if}
          </tbody>
        </table>
      </section>
    </div>

    <div class="mt-6 p-3 text-[11px] flex gap-2" style="background:var(--paper-2);border:1px solid var(--rule);color:var(--ink-2)">
      <span style="color:var(--accent)">ⓘ</span>
      <span>Every order — including rejections — is logged to <span class="font-mono">t212_orders</span> for an independent audit trail.</span>
    </div>

    {#if error}
      <div class="mt-4 p-3 text-[11px] font-mono" style="background:rgba(239,68,68,0.06);border:1px solid rgba(239,68,68,0.4);color:var(--negative)">
        <div class="font-semibold mb-1">T212 API errors</div>
        <div style="white-space:pre-wrap;word-break:break-word">{error}</div>
        <div class="mt-2 text-[10px]" style="color:var(--ink-mute)">
          Visit <a href="/api/t212/diag" class="underline" target="_blank">/api/t212/diag</a> for a per-endpoint breakdown.
        </div>
      </div>
    {/if}

    {#if drawerTicker !== null}
      <OrderDrawer initialTicker={drawerTicker} {positions} {cash}
        onClose={() => drawerTicker = null}
        onSubmitted={refresh} />
    {/if}
  {/if}
</div>
