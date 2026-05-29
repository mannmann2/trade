<script lang="ts">
  import type { Scenario } from '$lib/types';
  interface Props {
    scenarios: { bull: Scenario; base: Scenario; bear: Scenario };
    currentPrice: number;
  }
  let { scenarios, currentPrice }: Props = $props();
  let targets = $derived([
    { label: 'BEAR', ...scenarios.bear, color: 'var(--negative)' },
    { label: 'BASE', ...scenarios.base, color: 'var(--accent)' },
    { label: 'BULL', ...scenarios.bull, color: 'var(--positive)' }
  ]);
  let allPrices = $derived(targets.map(t => t.price_target).concat([currentPrice]));
  let mn = $derived(Math.min(...allPrices) * 0.95);
  let mx = $derived(Math.max(...allPrices) * 1.05);
  const pos = (v: number) => ((v - mn) / (mx - mn)) * 100;
</script>

<div class="w-full">
  <div class="relative h-7 mb-1">
    <div class="absolute inset-x-0 top-1/2 -translate-y-1/2 h-px" style="background:var(--rule)"></div>
    <div class="absolute" style="left:{pos(currentPrice)}%;top:0;bottom:0;width:1px;background:var(--ink)">
      <div class="absolute -top-1.5 -translate-x-1/2 text-[9px] font-mono whitespace-nowrap" style="color:var(--ink)">spot</div>
    </div>
    {#each targets as t, i}
      <div class="absolute -translate-x-1/2" style="left:{pos(t.price_target)}%;top:50%">
        <div class="w-2 h-2 rotate-45 -mt-1" style="background:{t.color}"></div>
      </div>
      <div class="absolute -translate-x-1/2 text-[9px] font-mono whitespace-nowrap" style="left:{pos(t.price_target)}%;bottom:-16px;color:{t.color}">
        {t.label} ${t.price_target}
      </div>
    {/each}
  </div>
  <div class="mt-6 flex h-2.5 rounded overflow-hidden" style="border:1px solid var(--rule)">
    {#each targets as t, i}
      <div title="{t.label} {t.probability_pct}%" style="width:{t.probability_pct}%;background:{t.color};opacity:0.7"></div>
    {/each}
  </div>
  <div class="mt-1 flex justify-between text-[9px] font-mono" style="color:var(--ink-mute)">
    {#each targets as t, i}
      <span>{t.label} {t.probability_pct}%</span>
    {/each}
  </div>
</div>
