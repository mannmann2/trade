<script lang="ts">
  import type { OptionsBlock, TechnicalsBlock } from '$lib/types';
  import { fmtNum, fmtPrice } from '$lib/fmt';
  let { options, tech }: { options: OptionsBlock; tech: TechnicalsBlock } = $props();
</script>

<div class="grid grid-cols-2 gap-8">
  <!-- Options -->
  <section>
    <div class="section-label mb-3">Options flow</div>
    <div class="flex items-baseline gap-5 text-xs font-mono text-ink-2 mb-3">
      <span><span class="text-ink-mute">IV 30d</span> {fmtNum(options.iv_30d_pct, 1)}%</span>
      <span><span class="text-ink-mute">P/C vol</span> {fmtNum(options.put_call_volume_ratio, 2)}</span>
      <span><span class="text-ink-mute">P/C OI</span> {fmtNum(options.put_call_oi_ratio, 2)}</span>
      {#if options.front_expiry}<span class="text-ink-mute">front {options.front_expiry}</span>{/if}
    </div>
    {#if options.notable_strikes.length}
      <table class="dense-table">
        <thead>
          <tr>
            <th class="w-10">Type</th>
            <th>Expiry</th>
            <th class="right">Strike</th>
            <th class="right">OI</th>
            <th class="right">Vol</th>
            <th class="right">IV</th>
          </tr>
        </thead>
        <tbody>
          {#each options.notable_strikes as o}
            <tr>
              <td><span class="chip { o.type === 'call' ? 'chip-positive' : 'chip-negative' }">{o.type}</span></td>
              <td class="num font-mono text-xs">{o.expiry}</td>
              <td class="right num">${fmtPrice(o.strike)}</td>
              <td class="right num">{fmtNum(o.oi)}</td>
              <td class="right num text-xs">{fmtNum(o.vol_today)}</td>
              <td class="right num text-xs">{o.iv_pct ? `${o.iv_pct.toFixed(1)}%` : '—'}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </section>

  <!-- Technicals -->
  <section>
    <div class="section-label mb-3">Technical</div>
    <table class="dense-table mb-3">
      <tbody>
        <tr>
          <td class="mute">50d MA</td><td class="right num">${fmtPrice(tech.ma_50)}</td>
          <td class="mute">200d MA</td><td class="right num">${fmtPrice(tech.ma_200)}</td>
        </tr>
        <tr>
          <td class="mute">RSI(14)</td><td class="right num">{fmtNum(tech.rsi_14, 1)}</td>
          <td class="mute">Vol</td><td class="text-xs mute">{tech.volume_pattern ?? '—'}</td>
        </tr>
      </tbody>
    </table>
    <div class="text-xs flex gap-8">
      <div>
        <div class="text-ink-mute mb-1">Support</div>
        <div class="font-mono space-x-2">
          {#each tech.support as s}<span class="text-positive">${fmtPrice(s)}</span>{/each}
          {#if !tech.support.length}<span class="mute">—</span>{/if}
        </div>
      </div>
      <div>
        <div class="text-ink-mute mb-1">Resistance</div>
        <div class="font-mono space-x-2">
          {#each tech.resistance as r}<span class="text-negative">${fmtPrice(r)}</span>{/each}
          {#if !tech.resistance.length}<span class="mute">—</span>{/if}
        </div>
      </div>
    </div>
  </section>
</div>
