<script lang="ts">
  import type { OwnershipBlock } from '$lib/types';
  import { fmtNum, deltaClass } from '$lib/fmt';
  let { ownership }: { ownership: OwnershipBlock } = $props();

  const polChip = $derived(
    ownership.politician_net_30d === 'net buy'  ? 'chip-positive'
    : ownership.politician_net_30d === 'net sell' ? 'chip-negative'
    : 'chip'
  );
</script>

<section>
  <div class="flex items-baseline gap-3 mb-3">
    <span class="section-label">Ownership & Positioning</span>
    <span class="text-2xs text-ink-mute">13F as of {ownership.quarter ?? '—'}</span>
    <span class="text-2xs text-ink-mute">·</span>
    <span class="text-2xs text-ink-mute">Politicians 30d:</span>
    <span class="chip {polChip}">{ownership.politician_net_30d}</span>
  </div>

  <div class="grid grid-cols-2 gap-8">
    <div>
      <div class="text-xs text-positive mb-1.5">▲ Top buyers last quarter</div>
      <table class="dense-table">
        <tbody>
          {#each ownership.top_13f_buyers_last_q as b}
            <tr>
              <td class="text-ink">{b.fund_name}</td>
              <td class="right num up">+${fmtNum(b.delta_value_m, 1)}M</td>
              <td class="right num mute text-xs">+{fmtNum(b.delta_shares_m, 2)}M sh</td>
            </tr>
          {:else}
            <tr><td class="mute text-xs" colspan="3">no curated funds added in latest quarter</td></tr>
          {/each}
        </tbody>
      </table>
    </div>
    <div>
      <div class="text-xs text-negative mb-1.5">▼ Top sellers last quarter</div>
      <table class="dense-table">
        <tbody>
          {#each ownership.top_13f_sellers_last_q as s}
            <tr>
              <td class="text-ink">{s.fund_name}</td>
              <td class="right num down">${fmtNum(s.delta_value_m, 1)}M</td>
              <td class="right num mute text-xs">{fmtNum(s.delta_shares_m, 2)}M sh</td>
            </tr>
          {:else}
            <tr><td class="mute text-xs" colspan="3">no curated funds reduced in latest quarter</td></tr>
          {/each}
        </tbody>
      </table>
    </div>
  </div>
</section>
