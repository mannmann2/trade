<script lang="ts">
  import type { MacroBlock } from '$lib/types';
  import { fmtPct, fmtNum, deltaClass } from '$lib/fmt';
  let { macro }: { macro: MacroBlock } = $props();
</script>

<div class="text-xs font-mono text-ink-2 flex items-center gap-5 flex-wrap py-3 px-1">
  <span class="section-label !text-2xs">Macro</span>
  <span><span class="text-ink-mute">10Y</span> {macro.ust_10y_pct ?? '—'}%</span>
  <span><span class="text-ink-mute">SPX</span> {fmtNum(macro.spx_level, 0)}
    <span class={deltaClass(macro.spx_change_1m_pct) + ' ml-1'}>{fmtPct(macro.spx_change_1m_pct)} 1M</span>
  </span>
  <span><span class="text-ink-mute">RSI</span> {macro.spx_rsi_14 ?? '—'}</span>
  <span><span class="text-ink-mute">VIX</span> {macro.vix ?? '—'}</span>
  <span class="italic text-ink-mute">— {macro.regime_note}</span>
</div>
