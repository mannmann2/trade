<script lang="ts">
  import type { PeerRow } from '$lib/types';
  import { fmtMcap, fmtNum, fmtPct, deltaClass } from '$lib/fmt';
  let { peers, focus }: { peers: PeerRow[]; focus: string } = $props();
</script>

<section>
  <div class="section-label mb-3">Peers</div>
  <table class="dense-table">
    <thead>
      <tr>
        <th>Ticker</th>
        <th class="right">MCap</th>
        <th class="right">P/E Fwd</th>
        <th class="right">P/S TTM</th>
        <th class="right">GM%</th>
        <th class="right">1M</th>
      </tr>
    </thead>
    <tbody>
      {#each peers as p}
        <tr class={p.ticker === focus ? 'bg-accent-soft' : ''}>
          <td class="font-mono font-bold">{p.ticker}</td>
          <td class="right num">{fmtMcap(p.mcap_b)}</td>
          <td class="right num">{fmtNum(p.pe_fwd, 1)}</td>
          <td class="right num">{fmtNum(p.ps_ttm, 1)}</td>
          <td class="right num">{fmtPct(p.gm_pct, 0, false)}</td>
          <td class="right num {deltaClass(p.perf_1m_pct)}">{fmtPct(p.perf_1m_pct)}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</section>
