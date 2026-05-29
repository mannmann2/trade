<script lang="ts">
  import type { Catalyst, Risk, Severity } from '$lib/types';
  import { fmtDate } from '$lib/fmt';
  let { catalysts, risks }: { catalysts: Catalyst[]; risks: Risk[] } = $props();

  function impactChip(s: Severity): string {
    return s === 'high' ? 'chip-negative' : s === 'medium' ? 'chip-warning' : 'chip';
  }

  function dateLabel(d: string): string {
    if (!d || d === 'TBD') return 'TBD';
    return fmtDate(d, 'short');
  }
</script>

<div class="grid grid-cols-2 gap-8">
  <!-- Catalysts -->
  <section>
    <div class="section-label mb-3">Catalysts</div>
    <table class="dense-table">
      <thead>
        <tr>
          <th class="w-20">Date</th>
          <th class="w-16">Type</th>
          <th>Title</th>
          <th class="w-16">Impact</th>
        </tr>
      </thead>
      <tbody>
        {#each catalysts as c}
          <tr>
            <td class="num font-mono">{dateLabel(c.date)}</td>
            <td class="mute text-xs uppercase">{c.type}</td>
            <td>
              <div class="text-ink">{c.title}</div>
              {#if c.notes}<div class="text-xs text-ink-mute mt-0.5">{c.notes}</div>{/if}
            </td>
            <td><span class="chip {impactChip(c.impact)}">{c.impact}</span></td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>

  <!-- Risks -->
  <section>
    <div class="section-label mb-3">Risks</div>
    <table class="dense-table">
      <thead>
        <tr>
          <th>Risk</th>
          <th class="w-14">Prob</th>
          <th class="w-14">Impact</th>
        </tr>
      </thead>
      <tbody>
        {#each risks as r}
          <tr>
            <td>
              <div class="text-ink">{r.risk}</div>
              {#if r.mitigant}
                <div class="text-xs text-ink-mute mt-0.5">
                  <span class="text-positive">mitigant:</span> {r.mitigant}
                </div>
              {/if}
            </td>
            <td><span class="chip {impactChip(r.probability)}">{r.probability}</span></td>
            <td><span class="chip {impactChip(r.impact)}">{r.impact}</span></td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>
</div>
