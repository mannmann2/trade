<script lang="ts">
  import type { FinancialsRow, ValuationBlock, ConsensusBlock } from '$lib/types';
  import { fmtNum, fmtPct, fmtPrice, deltaClass } from '$lib/fmt';
  let { financials, valuation, consensus }: {
    financials: FinancialsRow[]; valuation: ValuationBlock; consensus: ConsensusBlock;
  } = $props();

  const totalCons   = $derived(consensus.analyst_count ?? 0);
  const ratingLabel = $derived(consensus.recommendation
    ? consensus.recommendation.replace(/_/g, ' ')
    : '—');
</script>

<div class="grid grid-cols-[1fr_1fr_1fr] gap-8">
  <!-- Financials -->
  <section>
    <div class="section-label mb-3">Financials — last 6Q</div>
    <table class="dense-table">
      <thead>
        <tr>
          <th>Period</th>
          <th class="right">Rev</th>
          <th class="right">YoY</th>
          <th class="right">GM%</th>
          <th class="right">OM%</th>
        </tr>
      </thead>
      <tbody>
        {#each financials as q}
          <tr>
            <td class="num">{q.period}</td>
            <td class="right num">${fmtNum(q.revenue_b, 1)}B</td>
            <td class="right num {deltaClass(q.rev_yoy_pct ?? null)}">{fmtPct(q.rev_yoy_pct ?? null)}</td>
            <td class="right num">{fmtPct(q.gm_pct, 0, false)}</td>
            <td class="right num">{fmtPct(q.om_pct, 0, false)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>

  <!-- Valuation -->
  <section>
    <div class="section-label mb-3">Valuation</div>
    <table class="dense-table">
      <tbody>
        <tr><td class="mute">P/E TTM</td><td class="right num">{fmtNum(valuation.pe_ttm, 1)}</td></tr>
        <tr><td class="mute">P/E Fwd</td>
          <td class="right num">
            {fmtNum(valuation.pe_fwd, 1)}
            {#if valuation.sector_pe_fwd}
              <span class="text-xs text-ink-mute ml-2">sec {fmtNum(valuation.sector_pe_fwd, 1)}</span>
            {/if}
          </td></tr>
        <tr><td class="mute">EV/EBITDA Fwd</td><td class="right num">{fmtNum(valuation.ev_ebitda_fwd, 1)}</td></tr>
        <tr><td class="mute">P/S TTM</td><td class="right num">{fmtNum(valuation.ps_ttm, 1)}</td></tr>
        <tr><td class="mute">FCF Yield</td><td class="right num">{fmtPct(valuation.fcf_yield_pct, 1, false)}</td></tr>
        <tr><td class="mute">Div Yield</td><td class="right num">{fmtPct(valuation.dividend_yield_pct, 2, false)}</td></tr>
      </tbody>
    </table>
  </section>

  <!-- Consensus -->
  <section>
    <div class="section-label mb-3">Street consensus</div>
    <table class="dense-table">
      <tbody>
        <tr>
          <td class="mute">Analysts</td>
          <td class="right num">{totalCons}</td>
        </tr>
        <tr>
          <td class="mute">Rating</td>
          <td class="right text-ink uppercase text-xs">{ratingLabel}</td>
        </tr>
        <tr>
          <td class="mute">Mean PT</td>
          <td class="right num font-semibold text-accent">${fmtPrice(consensus.mean_pt)}</td>
        </tr>
        <tr>
          <td class="mute">High / Low</td>
          <td class="right num text-xs">
            <span class="up">${fmtPrice(consensus.high_pt)}</span>
            <span class="mute mx-1">/</span>
            <span class="down">${fmtPrice(consensus.low_pt)}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</div>
