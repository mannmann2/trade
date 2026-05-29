<script lang="ts">
  import type { Scenario } from '$lib/types';
  import { fmtPrice, fmtPct, deltaClass } from '$lib/fmt';
  let { scenarios }: { scenarios: { bull: Scenario; base: Scenario; bear: Scenario } } = $props();

  const rows = $derived([
    { label: 'Bull', s: scenarios.bull, color: 'text-positive border-positive/40 bg-positive/[0.04]' },
    { label: 'Base', s: scenarios.base, color: 'text-accent   border-accent/40   bg-accent-soft' },
    { label: 'Bear', s: scenarios.bear, color: 'text-negative border-negative/40 bg-negative/[0.04]' }
  ]);
</script>

<section>
  <div class="section-label mb-3">Scenarios</div>
  <table class="dense-table">
    <thead>
      <tr>
        <th class="w-16">Case</th>
        <th class="right w-20">PT</th>
        <th class="right w-20">Return</th>
        <th class="right w-20">Prob</th>
        <th>Must be true</th>
      </tr>
    </thead>
    <tbody>
      {#each rows as row}
        <tr>
          <td>
            <span class="chip {row.color}">{row.label}</span>
          </td>
          <td class="right num font-semibold">${fmtPrice(row.s.price_target)}</td>
          <td class="right num {deltaClass(row.s.return_pct)}">{fmtPct(row.s.return_pct)}</td>
          <td class="right num">
            <div class="inline-flex items-baseline gap-2">
              <span>{row.s.probability_pct}%</span>
              <div class="w-12 h-1.5 bg-paper-3 rounded-sm overflow-hidden">
                <div class="h-full bg-accent/60" style="width: {row.s.probability_pct}%"></div>
              </div>
            </div>
          </td>
          <td>
            <ul class="space-y-0.5">
              {#each row.s.must_be_true as cond}
                <li class="text-xs text-ink-2 before:content-['▸'] before:text-ink-mute before:mr-2">{cond}</li>
              {/each}
            </ul>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</section>
