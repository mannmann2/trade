<script lang="ts">
  import type { LegislatorDetail } from '$lib/types';

  interface Props { detail: LegislatorDetail; onClose: () => void }
  let { detail, onClose }: Props = $props();

  let trades = $derived(detail.trades ?? []);

  // Compute KPIs from trades
  const cutoff30 = (() => { const d = new Date(); d.setDate(d.getDate() - 30); return d.toISOString().slice(0, 10); })();
  let trades30 = $derived(trades.filter(t => (t.published_date ?? '') >= cutoff30));
  let buyCount30 = $derived(trades30.filter(t => t.side === 'buy').length);
  let sellCount30 = $derived(trades30.filter(t => t.side === 'sell').length);
  let netDir = $derived<'buy' | 'sell' | 'flat'>(buyCount30 > sellCount30 ? 'buy' : buyCount30 < sellCount30 ? 'sell' : 'flat');

  let topTickers = $derived.by(() => {
    const agg: Record<string, { ticker: string; buys: number; sells: number; total: number }> = {};
    trades.forEach(t => {
      if (!t.ticker) return;
      if (!agg[t.ticker]) agg[t.ticker] = { ticker: t.ticker, buys: 0, sells: 0, total: 0 };
      if (t.side === 'buy') agg[t.ticker].buys++;
      else if (t.side === 'sell') agg[t.ticker].sells++;
      agg[t.ticker].total++;
    });
    return Object.values(agg).sort((a, b) => b.total - a.total).slice(0, 6);
  });

  let partyChip = $derived(detail.party?.startsWith('R') ? 'chip-negative' : 'chip-accent');
  let photoUrl = $derived(detail.photo_url ?? `https://theunitedstates.io/images/congress/225x275/${detail.bioguide_id.toUpperCase()}.jpg`);
  let photoFailed = $state(false);
  // Reset photoFailed whenever the displayed legislator changes
  $effect(() => {
    detail.bioguide_id; // track reactive dependency
    photoFailed = false;
  });
  let age = $derived(detail.birth_year ? new Date().getFullYear() - parseInt(detail.birth_year) : null);
</script>

<div class="lg:sticky lg:top-[88px]" style="background:var(--paper-2);border:1px solid var(--rule)">
  <div class="p-3 flex items-start gap-3" style="border-bottom:1px solid var(--rule)">
    <div class="w-14 h-14 rounded overflow-hidden flex-shrink-0" style="background:var(--paper-3)">
      {#if !photoFailed}
        <img src={photoUrl} alt={detail.full_name} class="w-full h-full object-cover object-top"
          onerror={() => photoFailed = true} />
      {:else}
        <div class="w-full h-full flex items-center justify-center" style="color:var(--ink-mute)">
          <span class="font-mono text-[10px]">{detail.full_name.split(' ').map(p => p[0]).join('').slice(0, 2)}</span>
        </div>
      {/if}
    </div>
    <div class="flex-1 min-w-0">
      <div class="flex items-center gap-1.5">
        {#if detail.party}<span class="chip {partyChip}">{detail.party.slice(0, 1)}</span>{/if}
        <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{detail.chamber ?? ''} {detail.state ? `· ${detail.state}` : ''} {detail.district ?? ''}</span>
      </div>
      <div class="font-semibold text-[13px] mt-0.5">{detail.full_name}</div>
      {#if detail.leadership_role}<div class="text-[10px] italic" style="color:var(--accent)">{detail.leadership_role}</div>{/if}
      <div class="flex items-center gap-2 mt-1">
        {#if detail.twitter_account}
          <a href="https://twitter.com/{detail.twitter_account}" target="_blank" rel="noopener"
            class="text-[10px] font-mono" style="color:var(--ink-mute)">@{detail.twitter_account}</a>
        {/if}
        {#if detail.official_url}
          <a href={detail.official_url} target="_blank" rel="noopener"
            class="text-[10px] font-mono" style="color:var(--ink-mute)">official site ↗</a>
        {/if}
      </div>
    </div>
    <button onclick={onClose} class="text-[14px]" style="color:var(--ink-mute)">×</button>
  </div>

  <div class="grid grid-cols-3 gap-3 p-3" style="border-bottom:1px solid var(--rule)">
    <div>
      <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">30d trades</div>
      <div class="text-[14px] font-mono font-semibold mt-0.5">{trades30.length}</div>
    </div>
    <div>
      <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">B / S 30d</div>
      <div class="text-[14px] font-mono font-semibold mt-0.5"><span class="up">{buyCount30}</span> / <span class="down">{sellCount30}</span></div>
    </div>
    <div>
      <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Net dir.</div>
      <div class="text-[14px] font-mono font-semibold capitalize mt-0.5" style="color:{netDir === 'buy' ? 'var(--positive)' : netDir === 'sell' ? 'var(--negative)' : 'var(--ink-2)'}">{netDir}</div>
    </div>
  </div>

  {#if detail.congress_updated_at}
    <div class="grid grid-cols-3 gap-0" style="border-bottom:1px solid var(--rule)">
      {#each [
        { lbl: 'Bills spons.', val: detail.bills_sponsored?.toLocaleString() ?? '—' },
        { lbl: 'Co-sponsored', val: detail.bills_cosponsored?.toLocaleString() ?? '—' },
        { lbl: 'Age', val: age != null ? String(age) : '—' },
      ] as s}
        <div class="p-3">
          <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">{s.lbl}</div>
          <div class="text-[13px] font-mono font-semibold mt-0.5">{s.val}</div>
        </div>
      {/each}
    </div>
  {/if}

  {#if topTickers.length > 0}
    <div class="p-3" style="border-bottom:1px solid var(--rule)">
      <div class="text-[9px] font-mono uppercase tracking-wider mb-2" style="color:var(--ink-mute)">Top tickers · {topTickers.length}</div>
      <table class="dense-table">
        <thead><tr><th>Ticker</th><th class="right">B</th><th class="right">S</th><th>Mix</th></tr></thead>
        <tbody>
          {#each topTickers as t}
            {@const ratio = t.total ? (t.buys / t.total) : 0}
            <tr>
              <td class="font-mono font-bold" style="color:var(--accent)">{t.ticker}</td>
              <td class="right num up">{t.buys}</td>
              <td class="right num down">{t.sells}</td>
              <td>
                <div class="flex h-1.5 rounded overflow-hidden" style="background:var(--paper-3);width:60px">
                  <div style="width:{ratio * 100}%;background:var(--positive)"></div>
                  <div style="width:{(1 - ratio) * 100}%;background:var(--negative)"></div>
                </div>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

  <div class="p-3" style="border-bottom:1px solid var(--rule)">
    <div class="text-[9px] font-mono uppercase tracking-wider mb-1.5" style="color:var(--ink-mute)">Committees</div>
    {#if !detail.committees?.length}
      <span class="text-[11px] italic" style="color:var(--ink-mute)">no committee assignments on file</span>
    {:else}
      <div class="flex flex-wrap gap-1">
        {#each detail.committees as c}<span class="chip" title={c.role ?? ''}>{c.committee}</span>{/each}
      </div>
    {/if}
  </div>

  <div class="p-3">
    <div class="text-[9px] font-mono uppercase tracking-wider mb-2" style="color:var(--ink-mute)">Recent trades · {trades.length}</div>
    <div class="space-y-1 max-h-[400px] overflow-y-auto">
      {#each trades.slice(0, 50) as t}
        <div class="flex items-center gap-2 py-1 px-1.5 text-[11px] rounded" style="background:rgba(255,255,255,0.015)">
          <span class="font-mono" style="color:var(--ink-mute);width:50px">{(t.traded_date ?? '').slice(5)}</span>
          <span class="font-mono font-bold" style="color:var(--accent);width:50px">{t.ticker ?? '—'}</span>
          <span class={t.side === 'buy' ? 'up' : 'down'} style="width:30px">{t.side ?? ''}</span>
          <span class="font-mono num ml-auto" style="color:var(--ink-2)">{t.amount_range ?? ''}</span>
        </div>
      {/each}
    </div>
  </div>
</div>
