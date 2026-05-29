<script lang="ts">
  import { onMount } from 'svelte';
  import { research } from '$lib/api';
  import Sparkline from '$lib/charts/Sparkline.svelte';
  import ScenarioBar from '$lib/charts/ScenarioBar.svelte';
  import PeerScatter from '$lib/charts/PeerScatter.svelte';
  import FlowBars from '$lib/charts/FlowBars.svelte';
  import ConvictionDots from '$lib/charts/ConvictionDots.svelte';
  import CalendarDrawer from '$lib/research/CalendarDrawer.svelte';
  import type { ResearchDayMeta, ResearchDayFull, ResearchReport, Flag } from '$lib/types';

  let days = $state<ResearchDayMeta[]>([]);
  let currentKey = $state<string | null>(null); // "date|ticker"
  let report = $state<ResearchReport | null>(null);
  let loading = $state(false);
  let error = $state('');
  let running = $state(false);

  async function runToday() {
    running = true; error = '';
    try { await research.run(); await refresh(); }
    catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { running = false; }
  }

  onMount(async () => { await refresh(); });

  async function refresh() {
    loading = true; error = '';
    try {
      const list = await research.days(90);
      days = list;
      if (list.length && !currentKey) await selectDay(list[0].date, list[0].ticker);
    } catch (e: any) {
      error = e?.body?.detail ?? String(e?.message ?? e);
    } finally { loading = false; }
  }
  async function selectDay(date: string, ticker: string) {
    loading = true; error = '';
    try {
      const day: ResearchDayFull = await research.day(date, ticker);
      if (day.report) { report = day.report; currentKey = `${date}|${ticker}`; }
    } catch (e: any) { error = e?.body?.detail ?? String(e?.message ?? e); }
    finally { loading = false; }
  }

  // Helpers
  const fmtPct = (v: number | null | undefined, d = 1) =>
    v == null ? '—' : `${v >= 0 ? '+' : ''}${v.toFixed(d)}%`;
  const fmtMcap = (b: number | null | undefined) =>
    b == null ? '—' : b >= 1000 ? `${(b / 1000).toFixed(2)}T` : `${b.toFixed(1)}B`;

  function richText(s: string) {
    // returns array of { type, value }
    return s.split(/(\*\*[^*]+\*\*|\*[^*]+\*|\[\d+\])/g).map((t) => {
      if (/^\*\*[^*]+\*\*$/.test(t)) return { type: 'b', value: t.slice(2, -2) };
      if (/^\*[^*]+\*$/.test(t))     return { type: 'i', value: t.slice(1, -1) };
      const cm = /^\[(\d+)\]$/.exec(t);
      if (cm) return { type: 'cite', value: cm[1] };
      return { type: 'text', value: t };
    });
  }

  const stanceStyle = (rating: string) => {
    if (rating === 'overweight')  return { c: 'var(--positive)', bg: 'rgba(34,197,94,0.10)',  bd: 'rgba(34,197,94,0.55)' };
    if (rating === 'underweight') return { c: 'var(--negative)', bg: 'rgba(239,68,68,0.10)',   bd: 'rgba(239,68,68,0.55)' };
    return { c: 'var(--ink-2)', bg: 'var(--paper-3)', bd: 'var(--rule)' };
  };
  const impactChip = (v: string) => v === 'high' ? 'chip-negative' : v === 'medium' ? 'chip-warning' : 'chip';
  const ratingRank = (r: string) => ({ underweight: 0, neutral: 1, overweight: 2 } as Record<string, number>)[r] ?? 1;
  const sevColor = (v: string) => v === 'high' ? 'var(--negative)' : v === 'medium' ? 'var(--warning)' : 'var(--ink-mute)';
</script>

<div class="flex flex-col lg:flex-row gap-5 lg:gap-6" data-screen-label="Research">
  <div class="flex-1 min-w-0">
  {#if !report}
    {#if loading}
      <div class="text-center py-12" style="color:var(--ink-mute);font-size:11px">loading…</div>
    {:else}
      <div class="border rounded-lg p-8 text-center" style="border-color:var(--rule);background:var(--paper-2)">
        <div class="text-[20px] font-semibold mb-2">No reports yet</div>
        <div class="text-[12px] mb-5" style="color:var(--ink-2)">The daily research agent runs at 06:30 ET. You can kick off today's report manually.</div>
        <button class="btn btn-accent" onclick={runToday} disabled={running}>
          {running ? 'running…' : "▶ Run today's report"}
        </button>
        {#if error}<div class="mt-4 text-xs" style="color:var(--negative)">{error}</div>{/if}
      </div>
    {/if}
  {:else}

    <!-- ZONE 1: HERO STRIP -->
    <section class="-mx-3 sm:-mx-6">
      <div class="px-3 sm:px-6 pt-2 pb-4 max-w-[1440px] mx-auto">
        <div class="flex flex-col lg:flex-row lg:items-start gap-4 lg:gap-6">
          <div class="flex-shrink-0">
            <div class="text-[10px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">{report.date} · daily research</div>
            <div class="flex items-center gap-3 mt-1">
              <span class="text-[34px] font-bold font-mono tracking-tight leading-none">{report.ticker}</span>
            </div>
            <div class="mt-0.5 text-[12px]" style="color:var(--ink-2)">
              {report.name} · <span style="color:var(--ink-mute)">{report.sector}</span>
            </div>
            <div class="mt-3 flex items-center gap-2">
              <span class="inline-flex items-center gap-1.5 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider rounded"
                    style="color:{stanceStyle(report.stance.rating).c};background:{stanceStyle(report.stance.rating).bg};border:1px solid {stanceStyle(report.stance.rating).bd}">
                <span>{report.stance.rating}</span>
                <span style="color:{stanceStyle(report.stance.rating).c};opacity:0.6">·</span>
                <span>{report.stance.horizon}</span>
              </span>
              <span class="text-[10px] font-mono uppercase" style="color:var(--ink-mute)">conv</span>
              <ConvictionDots value={report.stance.conviction} />
            </div>
            {#if report.stance_drift}
              {@const sd = report.stance_drift}
              {@const up = ratingRank(report.stance.rating) > ratingRank(sd.prev_rating)}
              {@const down = ratingRank(report.stance.rating) < ratingRank(sd.prev_rating)}
              <div class="mt-2 inline-flex items-center gap-2 px-2 py-1 rounded text-[10px] font-mono"
                   style="background:var(--paper-2);border:1px solid var(--rule);color:var(--ink-2)"
                   title="vs prior report {sd.prev_date}">
                <span class="uppercase tracking-wider" style="color:var(--ink-mute)">since {sd.prev_date.slice(5)}</span>
                {#if sd.rating_changed}
                  <span style="color:{up ? 'var(--positive)' : down ? 'var(--negative)' : 'var(--ink-2)'}">
                    {up ? '▲' : down ? '▼' : '·'} {sd.prev_rating} → {report.stance.rating}
                  </span>
                {:else}
                  <span style="color:var(--ink-mute)">rating held</span>
                {/if}
                {#if sd.conviction_delta != null && sd.conviction_delta !== 0}
                  <span style="color:{sd.conviction_delta > 0 ? 'var(--positive)' : 'var(--negative)'}">conv {sd.conviction_delta > 0 ? '+' : ''}{sd.conviction_delta}</span>
                {/if}
                {#if sd.pt_change_pct != null && sd.pt_change_pct !== 0}
                  <span style="color:{sd.pt_change_pct > 0 ? 'var(--positive)' : 'var(--negative)'}">PT {fmtPct(sd.pt_change_pct)}</span>
                {/if}
              </div>
            {/if}
          </div>

          <div class="flex-shrink-0 lg:border-l pl-0 lg:pl-6 pt-3 lg:pt-0 border-t lg:border-t-0" style="border-color:var(--rule)">
            <div class="flex items-baseline gap-1.5">
              <span class="text-[36px] font-mono font-semibold tracking-tight leading-none">{report.identity.price?.toFixed(2) ?? '—'}</span>
              <span class="text-[11px] font-mono" style="color:var(--ink-mute)">USD</span>
            </div>
            <div class="mt-1 grid grid-cols-4 gap-x-4 gap-y-0.5">
              {#each [{ k: '1D', v: report.identity.change_1d_pct }, { k: '5D', v: report.identity.change_5d_pct }, { k: '1M', v: report.identity.change_1m_pct }, { k: 'YTD', v: report.identity.change_ytd_pct }] as d}
                <div class="text-center">
                  <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">{d.k}</div>
                  <div class="text-[12px] font-mono font-semibold" style="color:{(d.v ?? 0) >= 0 ? 'var(--positive)' : 'var(--negative)'}">{fmtPct(d.v)}</div>
                </div>
              {/each}
            </div>
          </div>

          <div class="flex-shrink-0 lg:border-l pl-0 lg:pl-6 pt-3 lg:pt-0 border-t lg:border-t-0 grid grid-cols-3 gap-x-5 gap-y-1.5 text-[11px]" style="border-color:var(--rule)">
            {#each [['Mcap', fmtMcap(report.identity.market_cap_b)], ['ADV', `${(report.identity.adv_30d_m ?? 0).toFixed(1)}M`], ['Beta', (report.identity.beta ?? 0).toFixed(2)], ['52w hi', (report.identity.high_52w ?? 0).toFixed(2)], ['52w lo', (report.identity.low_52w ?? 0).toFixed(2)], ['Short %', (report.identity.short_interest_pct ?? 0).toFixed(2)], ['Next ER', report.identity.next_earnings ?? '—'], ['PE fwd', (report.valuation.pe_fwd ?? 0).toFixed(1)], ['PT 12m', report.stance.price_target_12m.toFixed(0)]] as [k, v]}
              <div class="flex flex-col">
                <span class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">{k}</span>
                <span class="font-mono" style="color:var(--ink)">{v}</span>
              </div>
            {/each}
          </div>

          <div class="flex-1 min-w-0 lg:border-l pl-0 lg:pl-6 pt-3 lg:pt-0 border-t lg:border-t-0" style="border-color:var(--rule)">
            <div class="text-[9px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Levels</div>
            <div class="grid grid-cols-3 gap-x-5 gap-y-1.5 text-[11px]">
              <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">50d MA</div><div class="font-mono">${(report.technicals.ma_50 ?? 0).toFixed(2)}</div></div>
              <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">200d MA</div><div class="font-mono">${(report.technicals.ma_200 ?? 0).toFixed(2)}</div></div>
              <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">RSI(14)</div><div class="font-mono">{(report.technicals.rsi_14 ?? 0).toFixed(1)}</div></div>
            </div>
          </div>
        </div>
      </div>
      <div style="border-bottom:1px solid var(--rule)"></div>
    </section>

    <!-- Snapshot -->
    <div class="my-5">
      <div class="text-[14px] leading-[1.55]" style="color:var(--ink)">{report.snapshot}</div>
      <div class="text-[11px] mt-1.5 italic" style="color:var(--ink-mute)">— {report.stance.one_line}</div>
    </div>

    <!-- Macro line -->
    <div class="flex flex-wrap items-center gap-x-5 gap-y-1 text-[10px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">
      <span style="color:var(--ink-2)">Macro</span>
      <span class="flex items-center gap-1.5">UST 10Y <span style="color:var(--ink)">{(report.macro_context.ust_10y_pct ?? 0).toFixed(2)}%</span></span>
      <span class="flex items-center gap-1.5">SPX <span style="color:var(--ink)">{(report.macro_context.spx_level ?? 0).toLocaleString()}</span> <span>{fmtPct(report.macro_context.spx_change_1m_pct)} 1m</span></span>
      <span class="flex items-center gap-1.5">SPX RSI <span style="color:var(--ink)">{(report.macro_context.spx_rsi_14 ?? 0).toFixed(0)}</span></span>
      <span class="flex items-center gap-1.5">VIX <span style="color:var(--ink)">{(report.macro_context.vix ?? 0).toFixed(2)}</span></span>
      <span style="color:var(--ink-2)" class="lowercase tracking-normal italic">{report.macro_context.regime_note}</span>
    </div>

    <!-- ZONE 2 marker -->
    <div class="mt-6 mb-2">
      <div class="flex items-center gap-3 mb-1">
        <span class="font-mono text-[10px] tracking-[0.15em] uppercase font-bold" style="color:var(--accent)">02 / Analysis</span>
        <div class="flex-1 h-px" style="background:var(--rule)"></div>
      </div>
    </div>

    <div class="space-y-7">
      <!-- WhyPicked -->
      <div>
        <h2 class="section-label mb-3">Why this name</h2>
        <div class="flex flex-col-reverse lg:flex-row lg:items-start gap-4 lg:gap-6">
          <div class="flex-1 min-w-0">
            <p class="text-[13px] leading-[1.55]" style="color:var(--ink)">{report.why_picked.summary}</p>
            <table class="dense-table mt-3 w-full">
              <thead><tr>
                <th>Legislator</th><th>Chamber</th><th>Side</th><th>Traded</th>
                <th class="right">Lag</th><th class="right">Amount</th><th class="right">Price</th>
              </tr></thead>
              <tbody>
                {#each report.why_picked.trades as t}
                  <tr>
                    <td>
                      <a href="/politicians?id={t.bioguide_id ?? ''}" class="hover:underline">{t.full_name}</a>
                      <span class="chip ml-1.5 {t.party?.startsWith('R') ? 'chip-negative' : 'chip-accent'}">{(t.party ?? '').slice(0,1)}</span>
                    </td>
                    <td class="mute">{t.chamber} · {t.state ?? ''}</td>
                    <td><span class={t.side === 'buy' ? 'up' : 'down'}>{t.side}</span></td>
                    <td class="mute">{t.traded_date}</td>
                    <td class="right num mute">{t.filed_lag_days}d</td>
                    <td class="right num">{t.amount_range}</td>
                    <td class="right num">${t.price?.toFixed(2)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
          <div class="w-full lg:w-[180px] flex-shrink-0 pl-0 lg:pl-5 lg:border-l" style="border-color:var(--rule)">
            <div class="text-[9px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Picker score</div>
            <div class="text-[32px] font-mono font-semibold leading-none mt-1" style="color:var(--accent)">{(report.why_picked.score ?? 0).toFixed(2)}</div>
            <div class="text-[10px] font-mono mt-1" style="color:var(--ink-mute)">includes ×1.25 bipartisan bonus</div>
            <div class="mt-4 grid grid-cols-2 gap-y-1 text-[10px] font-mono">
              <span style="color:var(--ink-mute)">trades</span><span style="color:var(--ink)" class="text-right">{report.why_picked.trades.length}</span>
              <span style="color:var(--ink-mute)">buys/sells</span><span style="color:var(--ink)" class="text-right">{report.why_picked.trades.filter(t => t.side === 'buy').length} / {report.why_picked.trades.filter(t => t.side === 'sell').length}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Flags -->
      {#if report.flags?.length}
        <div>
          <h2 class="section-label mb-3">Flags <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {report.flags.length}</span></h2>
          <div class="space-y-2">
            {#each report.flags as f}
              <div class="flex items-start gap-3 p-2.5" style="background:var(--paper-2);border:1px solid var(--rule);border-left:2px solid {sevColor(f.severity)}">
                <div class="flex gap-1.5">
                  <span class="chip {impactChip(f.severity)}">{f.severity}</span>
                  <span class="chip">{f.type}</span>
                </div>
                <p class="text-[12px] flex-1 leading-relaxed" style="color:var(--ink)">
                  {#each richText(f.summary) as tok}
                    {#if tok.type === 'b'}<strong>{tok.value}</strong>{:else if tok.type === 'i'}<em>{tok.value}</em>{:else if tok.type === 'cite'}<span class="cite">{tok.value}</span>{:else}{tok.value}{/if}
                  {/each}
                  {#each (f.citations ?? []) as n}<span class="cite">{n}</span>{/each}
                </p>
              </div>
            {/each}
          </div>
        </div>
      {/if}

      <!-- Thesis -->
      <div>
        <h2 class="section-label mb-3">Thesis</h2>
        <div class="prose-ink text-[13px]">
          <p>{#each richText(report.thesis) as tok}{#if tok.type === 'b'}<strong>{tok.value}</strong>{:else if tok.type === 'i'}<em>{tok.value}</em>{:else if tok.type === 'cite'}<span class="cite">{tok.value}</span>{:else}{tok.value}{/if}{/each}</p>
        </div>
        <div class="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-4">
          {#each report.thesis_pillars as p, i}
            <div>
              <div class="flex items-center gap-2 mb-1.5">
                <span class="font-mono text-[9px] font-bold" style="color:var(--accent)">0{i + 1}</span>
                <h3 class="text-[12px] font-semibold" style="color:var(--ink)">{p.title}</h3>
              </div>
              <p class="text-[12px] leading-[1.55] prose-ink" style="color:var(--ink-2)">
                {#each richText(p.body) as tok}{#if tok.type === 'b'}<strong>{tok.value}</strong>{:else if tok.type === 'i'}<em>{tok.value}</em>{:else if tok.type === 'cite'}<span class="cite">{tok.value}</span>{:else}{tok.value}{/if}{/each}
                {#each (p.citations ?? []) as n}<span class="cite">{n}</span>{/each}
              </p>
            </div>
          {/each}
        </div>
      </div>

      <!-- Scenarios -->
      <div>
        <h2 class="section-label mb-3">Scenarios</h2>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-5 mb-5">
          {#each [['bull', report.scenarios.bull, 'var(--positive)'], ['base', report.scenarios.base, 'var(--accent)'], ['bear', report.scenarios.bear, 'var(--negative)']] as [k, sc, c] (k)}
            {@const s = sc as typeof report.scenarios.bull}
            <div class="p-3" style="border-top:2px solid {c};background:var(--paper-2)">
              <div class="flex items-baseline justify-between">
                <span class="text-[10px] font-mono uppercase tracking-wider font-bold" style="color:{c}">{k}</span>
                <span class="text-[10px] font-mono" style="color:var(--ink-mute)">{s.probability_pct}% prob.</span>
              </div>
              <div class="mt-1 flex items-baseline gap-2">
                <span class="text-[20px] font-mono font-semibold" style="color:var(--ink)">${s.price_target}</span>
                <span class="text-[11px] font-mono" style="color:{s.return_pct >= 0 ? 'var(--positive)' : 'var(--negative)'}">{fmtPct(s.return_pct)}</span>
              </div>
              <ul class="mt-3 space-y-1 text-[11px]" style="color:var(--ink-2)">
                {#each s.must_be_true as m}
                  <li class="flex gap-1.5">
                    <span style="color:var(--ink-mute)">·</span>
                    <span class="leading-snug">{m}</span>
                  </li>
                {/each}
              </ul>
            </div>
          {/each}
        </div>
        <div class="px-3 pt-1 pb-2" style="border-top:1px solid var(--rule)">
          <ScenarioBar scenarios={report.scenarios} currentPrice={report.identity.price ?? 0} />
        </div>
      </div>

      <!-- Catalysts & Risks -->
      <div>
        <h2 class="section-label mb-3">Catalysts &amp; Risks</h2>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8">
          <div>
            <div class="text-[10px] font-mono uppercase mb-2" style="color:var(--ink-mute)">Catalysts · {report.catalysts.length}</div>
            <table class="dense-table">
              <thead><tr><th>Date</th><th>Type</th><th>Title</th><th>Impact</th></tr></thead>
              <tbody>
                {#each report.catalysts as c}
                  <tr>
                    <td class="font-mono">{c.date}</td>
                    <td class="mute">{c.type}</td>
                    <td>
                      <div>{c.title}</div>
                      {#if c.notes}<div class="text-[10px] mute mt-0.5">{c.notes}</div>{/if}
                    </td>
                    <td><span class="chip {impactChip(c.impact)}">{c.impact}</span></td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
          <div>
            <div class="text-[10px] font-mono uppercase mb-2" style="color:var(--ink-mute)">Risks · {report.risks.length}</div>
            <table class="dense-table">
              <thead><tr><th>Risk</th><th>Prob</th><th>Impact</th><th>Mitigant</th></tr></thead>
              <tbody>
                {#each report.risks as r}
                  <tr>
                    <td>{r.risk}</td>
                    <td><span class="chip {impactChip(r.probability)}">{r.probability}</span></td>
                    <td><span class="chip {impactChip(r.impact)}">{r.impact}</span></td>
                    <td class="mute text-[10.5px]">{r.mitigant}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Horizon views -->
      <div>
        <h2 class="section-label mb-3">Horizon views</h2>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {#each [['Swing', report.horizon_views.swing], ['3-month', report.horizon_views.three_month], ['12-month+', report.horizon_views.twelve_month]] as [span, v]}
            {@const view = v as typeof report.horizon_views.swing}
            <div class="p-3" style="background:var(--paper-2);border:1px solid var(--rule)">
              <div class="flex items-baseline justify-between mb-1">
                <span class="text-[10px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">{span}</span>
                <span class="chip" style="color:{view.view === 'constructive' ? 'var(--positive)' : view.view === 'cautious' ? 'var(--negative)' : 'var(--ink-2)'}">{view.view}</span>
              </div>
              <div class="text-[12px] leading-relaxed mb-2" style="color:var(--ink)">{view.notes}</div>
              <div class="flex gap-4 text-[10px] font-mono" style="color:var(--ink-mute)">
                {#if view.entry != null}<span>entry <span style="color:var(--ink)">${view.entry}</span></span>{/if}
                {#if view.entry_zone}<span>zone <span style="color:var(--ink)">${view.entry_zone[0]}–{view.entry_zone[1]}</span></span>{/if}
                {#if view.stop != null}<span>stop <span style="color:var(--negative)">${view.stop}</span></span>{/if}
                {#if view.target != null}<span>tgt <span style="color:var(--positive)">${view.target}</span></span>{/if}
              </div>
            </div>
          {/each}
        </div>
      </div>
    </div>

    <!-- ZONE 3 marker -->
    <div class="mt-10 mb-2">
      <div class="flex items-center gap-3 mb-1">
        <span class="font-mono text-[10px] tracking-[0.15em] uppercase font-bold" style="color:var(--accent)">03 / Reference</span>
        <div class="flex-1 h-px" style="background:var(--rule)"></div>
      </div>
    </div>

    <div class="space-y-7">
      <!-- Financials -->
      {#if report.financials}
      {@const ordered = [...report.financials].reverse()}
      {@const revSeries = ordered.map(f => f.revenue_b ?? 0)}
      {@const gmSeries  = ordered.map(f => f.gm_pct ?? 0)}
      <div>
        <div class="flex items-baseline gap-3 mb-2">
          <h3 class="text-[11px] font-mono uppercase tracking-wider font-semibold" style="color:var(--ink-2)">Financials</h3>
          <div class="flex items-center gap-4 ml-3 text-[9px] font-mono" style="color:var(--ink-mute)">
            <span class="flex items-center gap-1.5">rev <Sparkline data={revSeries} width={70} height={16} stroke="var(--accent)" /></span>
            <span class="flex items-center gap-1.5">gm <Sparkline data={gmSeries} width={70} height={16} stroke="var(--ink-2)" /></span>
          </div>
        </div>
        <table class="dense-table">
          <thead><tr>
            <th>Period</th><th class="right">Revenue</th><th class="right">YoY</th>
            <th class="right">Net inc.</th><th class="right">GM%</th><th class="right">OM%</th>
          </tr></thead>
          <tbody>
            {#each report.financials as f}
              <tr>
                <td class="font-mono">{f.period}</td>
                <td class="right num">${(f.revenue_b ?? 0).toFixed(1)}B</td>
                <td class="right num up">{fmtPct(f.rev_yoy_pct)}</td>
                <td class="right num">${(f.net_income_b ?? 0).toFixed(1)}B</td>
                <td class="right num">{(f.gm_pct ?? 0).toFixed(1)}</td>
                <td class="right num">{(f.om_pct ?? 0).toFixed(1)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {/if}

      <!-- Valuation & Consensus -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8">
        <div>
          <h3 class="text-[11px] font-mono uppercase tracking-wider font-semibold mb-2" style="color:var(--ink-2)">Valuation</h3>
          <table class="dense-table">
            <thead><tr><th>Metric</th><th class="right">Value</th><th class="right">Sector</th></tr></thead>
            <tbody>
              <tr><td>PE TTM</td><td class="right num">{(report.valuation.pe_ttm ?? 0).toFixed(1)}</td><td class="right num mute">—</td></tr>
              <tr><td>PE fwd</td><td class="right num">{(report.valuation.pe_fwd ?? 0).toFixed(1)}</td><td class="right num mute">{(report.valuation.sector_pe_fwd ?? 0).toFixed(1)}</td></tr>
              <tr><td>EV/EBITDA fwd</td><td class="right num">{(report.valuation.ev_ebitda_fwd ?? 0).toFixed(1)}</td><td class="right num mute">—</td></tr>
              <tr><td>P/S TTM</td><td class="right num">{(report.valuation.ps_ttm ?? 0).toFixed(1)}</td><td class="right num mute">—</td></tr>
              <tr><td>FCF yield</td><td class="right num">{(report.valuation.fcf_yield_pct ?? 0).toFixed(2)}%</td><td class="right num mute">—</td></tr>
              <tr><td>Div yield</td><td class="right num">{(report.valuation.dividend_yield_pct ?? 0).toFixed(2)}%</td><td class="right num mute">—</td></tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3 class="text-[11px] font-mono uppercase tracking-wider font-semibold mb-2" style="color:var(--ink-2)">Consensus</h3>
          <div class="grid grid-cols-3 gap-3 mb-3">
            <div>
              <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Analysts</div>
              <div class="text-[15px] font-mono font-semibold">{report.consensus.analyst_count}</div>
            </div>
            <div>
              <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Mean PT</div>
              <div class="text-[15px] font-mono font-semibold">${(report.consensus.mean_pt ?? 0).toFixed(0)}</div>
            </div>
            <div>
              <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Rating</div>
              <div class="text-[15px] font-mono font-semibold" style="color:var(--positive)">{report.consensus.recommendation}</div>
            </div>
          </div>
          {#if true}
          {@const low = report.consensus.low_pt ?? 0}
          {@const high = report.consensus.high_pt ?? 0}
          {@const mean = report.consensus.mean_pt ?? 0}
          {@const spot = report.identity.price ?? 0}
          {@const pos = (v: number) => ((v - low) / (high - low || 1)) * 100}
          <div>
            <div class="text-[10px] font-mono uppercase mb-1" style="color:var(--ink-mute)">PT range</div>
            <div class="relative h-6">
              <div class="absolute inset-x-0 top-1/2 -translate-y-1/2 h-1 rounded" style="background:var(--paper-3)"></div>
              <div class="absolute top-1/2 -translate-y-1/2 h-1 rounded" style="left:0%;width:{pos(mean)}%;background:var(--accent);opacity:0.4"></div>
              <div class="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-1 h-3" style="left:0;background:var(--ink-2)"></div>
              <div class="absolute top-0 text-[9px] font-mono" style="left:0;color:var(--ink-mute)">${low.toFixed(0)}</div>
              <div class="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-1 h-3" style="left:100%;background:var(--ink-2)"></div>
              <div class="absolute top-0 text-[9px] font-mono" style="right:0;color:var(--ink-mute)">${high.toFixed(0)}</div>
              <div class="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-1 h-4" style="left:{pos(mean)}%;background:var(--accent)"></div>
              <div class="absolute bottom-0 -translate-x-1/2 text-[9px] font-mono" style="left:{pos(mean)}%;color:var(--accent)">mean ${mean.toFixed(0)}</div>
              <div class="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-px h-5" style="left:{pos(spot)}%;background:var(--ink)"></div>
            </div>
          </div>
          {/if}
        </div>
      </div>

      <!-- Peers -->
      <div>
        <h2 class="section-label mb-3">Peers</h2>
        <div class="grid grid-cols-1 lg:grid-cols-[1fr_360px] gap-6">
          <table class="dense-table">
            <thead><tr>
              <th>Ticker</th><th class="right">Mcap</th><th class="right">PE fwd</th>
              <th class="right">P/S</th><th class="right">GM%</th>
              <th class="right">Rev growth</th><th class="right">1M perf</th>
            </tr></thead>
            <tbody>
              {#each report.peers as p}
                {@const focus = p.ticker === report.ticker}
                <tr style:background={focus ? 'rgba(79,140,255,0.05)' : undefined}>
                  <td class="font-mono {focus ? 'font-bold' : ''}" style:color={focus ? 'var(--accent)' : undefined}>{p.ticker}</td>
                  <td class="right num">${fmtMcap(p.mcap_b)}</td>
                  <td class="right num">{(p.pe_fwd ?? 0).toFixed(1)}</td>
                  <td class="right num">{(p.ps_ttm ?? 0).toFixed(1)}</td>
                  <td class="right num">{(p.gm_pct ?? 0).toFixed(1)}</td>
                  <td class="right num up">{fmtPct(p.rev_growth_pct)}</td>
                  <td class="right num {(p.perf_1m_pct ?? 0) >= 0 ? 'up' : 'down'}">{fmtPct(p.perf_1m_pct)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
          <div>
            <div class="text-[10px] font-mono uppercase mb-1" style="color:var(--ink-mute)">Growth vs valuation</div>
            <PeerScatter peers={report.peers as any} focus={report.ticker} />
          </div>
        </div>
      </div>

      <!-- Ownership -->
      <div>
        <h2 class="section-label mb-3">Ownership · {report.ownership.quarter}</h2>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8">
          <div>
            <div class="text-[10px] font-mono uppercase mb-2" style="color:var(--ink-mute)">Top 13F buyers · last Q</div>
            <FlowBars rows={report.ownership.top_13f_buyers_last_q} valueKey="delta_value_m" labelKey="fund_name" color="var(--positive)" />
          </div>
          <div>
            <div class="text-[10px] font-mono uppercase mb-2" style="color:var(--ink-mute)">Top 13F sellers · last Q</div>
            <FlowBars rows={report.ownership.top_13f_sellers_last_q} valueKey="delta_value_m" labelKey="fund_name" color="var(--negative)" />
          </div>
        </div>
        <div class="mt-4 grid grid-cols-3 gap-5">
          <div class="min-w-0">
            <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Politician net 30d</div>
            <div class="text-[15px] font-mono font-semibold capitalize">{report.ownership.politician_net_30d}</div>
          </div>
          {#if report.ownership.insider_net_3m_m != null}
            <div>
              <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Insider net 3m</div>
              <div class="text-[15px] font-mono font-semibold">${report.ownership.insider_net_3m_m.toFixed(0)}M</div>
              <div class="text-[10px] font-mono" style="color:{report.ownership.insider_net_3m_m < 0 ? 'var(--negative)' : 'var(--positive)'}">{report.ownership.insider_net_3m_m < 0 ? 'sell' : 'buy'}</div>
            </div>
          {/if}
          {#if report.ownership.institutional_pct != null}
            <div>
              <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Institutional</div>
              <div class="text-[15px] font-mono font-semibold">{report.ownership.institutional_pct.toFixed(1)}%</div>
            </div>
          {/if}
        </div>
      </div>

      <!-- Options & Technicals -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 lg:gap-8">
        <div>
          <h3 class="text-[11px] font-mono uppercase tracking-wider font-semibold mb-2" style="color:var(--ink-2)">Options flow</h3>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-3">
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">IV 30d</div><div class="text-[14px] font-mono font-semibold">{(report.options_flow.iv_30d_pct ?? 0).toFixed(1)}%</div></div>
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">P/C vol</div><div class="text-[14px] font-mono font-semibold">{(report.options_flow.put_call_volume_ratio ?? 0).toFixed(2)}</div></div>
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">P/C OI</div><div class="text-[14px] font-mono font-semibold">{(report.options_flow.put_call_oi_ratio ?? 0).toFixed(2)}</div></div>
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Front exp</div><div class="text-[14px] font-mono font-semibold">{report.options_flow.front_expiry?.slice(5)}</div></div>
          </div>
          <table class="dense-table">
            <thead><tr><th>Type</th><th>Exp</th><th class="right">Strike</th><th class="right">OI</th><th class="right">Vol</th><th class="right">IV</th></tr></thead>
            <tbody>
              {#each report.options_flow.notable_strikes as s}
                <tr>
                  <td><span class="chip {s.type === 'call' ? 'chip-positive' : 'chip-negative'}">{s.type}</span></td>
                  <td class="mute font-mono">{s.expiry.slice(5)}</td>
                  <td class="right num">{s.strike}</td>
                  <td class="right num">{(s.oi / 1000).toFixed(1)}k</td>
                  <td class="right num">{(s.vol_today / 1000).toFixed(1)}k</td>
                  <td class="right num">{(s.iv_pct ?? 0).toFixed(1)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <div>
          <h3 class="text-[11px] font-mono uppercase tracking-wider font-semibold mb-2" style="color:var(--ink-2)">Technicals</h3>
          <div class="grid grid-cols-3 gap-3 mb-3">
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">50d MA</div><div class="text-[14px] font-mono font-semibold">${(report.technicals.ma_50 ?? 0).toFixed(2)}</div></div>
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">200d MA</div><div class="text-[14px] font-mono font-semibold">${(report.technicals.ma_200 ?? 0).toFixed(2)}</div></div>
            <div><div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">RSI(14)</div><div class="text-[14px] font-mono font-semibold">{(report.technicals.rsi_14 ?? 0).toFixed(1)}</div></div>
          </div>
          <div class="space-y-1.5 text-[11px]">
            <div class="flex"><span class="w-24 text-[10px] font-mono uppercase" style="color:var(--ink-mute)">Support</span><span class="font-mono space-x-2">{#each report.technicals.support as s}<span style="color:var(--positive)">${s}</span>{/each}</span></div>
            <div class="flex"><span class="w-24 text-[10px] font-mono uppercase" style="color:var(--ink-mute)">Resistance</span><span class="font-mono space-x-2">{#each report.technicals.resistance as s}<span style="color:var(--negative)">${s}</span>{/each}</span></div>
            <div class="flex"><span class="w-24 text-[10px] font-mono uppercase" style="color:var(--ink-mute)">Volume</span><span class="italic" style="color:var(--ink-2)">{report.technicals.volume_pattern}</span></div>
          </div>
        </div>
      </div>

      <!-- News -->
      <div>
        <h2 class="section-label mb-3">News · last 14d <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {report.news.length}</span></h2>
        <table class="dense-table">
          <thead><tr><th>Date</th><th>Source</th><th>Headline</th><th>TLDR</th><th>·</th></tr></thead>
          <tbody>
            {#each report.news as n}
              <tr>
                <td class="font-mono mute">{n.date.slice(5)}</td>
                <td class="mute">{n.source}</td>
                <td><a href={n.url} class="hover:underline" style="color:var(--ink)">{n.headline}</a></td>
                <td class="mute text-[11px]">{n.tldr}</td>
                <td><span style="color:{n.sentiment === 'positive' ? 'var(--positive)' : n.sentiment === 'negative' ? 'var(--negative)' : 'var(--ink-mute)'};font-size:14px">●</span></td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>

      <!-- Sources -->
      <div>
        <h2 class="section-label mb-3">Sources <span class="ml-2 font-normal" style="color:var(--ink-mute)">· {report.sources.length}</span></h2>
        <ol class="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-1 text-[11px] font-mono" style="color:var(--ink-2)">
          {#each report.sources as s}
            <li class="flex gap-2">
              <span style="color:var(--accent);min-width:18px">[{s.n}]</span>
              <a href={s.url} class="truncate hover:underline" style="color:var(--ink)">{s.title}</a>
              <span style="color:var(--ink-mute)" class="ml-auto">{s.accessed}</span>
            </li>
          {/each}
        </ol>
      </div>
    </div>

    <footer class="mt-8 mb-4 text-[10px] font-mono flex items-center gap-4" style="color:var(--ink-mute)">
      <span>generated: {report.generated_at}</span>
    </footer>

    {#if error}<div class="text-xs" style="color:var(--negative)">{error}</div>{/if}
  {/if}
  </div>

  {#if days.length > 0}
    <CalendarDrawer days={days} current={currentKey} onSelect={selectDay} />
  {/if}
</div>
