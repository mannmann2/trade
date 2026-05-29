<script lang="ts">
  import type { HorizonView } from '$lib/types';
  import { fmtPrice } from '$lib/fmt';
  let { views }: { views: { swing: HorizonView; three_month: HorizonView; twelve_month: HorizonView } } = $props();

  const rows: Array<{ label: string; key: 'swing' | 'three_month' | 'twelve_month'; sub: string }> = [
    { label: 'Swing',  key: 'swing',         sub: '1–2 weeks' },
    { label: '3-month',key: 'three_month',   sub: 'positional' },
    { label: '12-month',key: 'twelve_month', sub: 'investment' }
  ];

  function viewChip(v: HorizonView['view']): string {
    return v === 'constructive' ? 'chip-positive' : v === 'cautious' ? 'chip-negative' : 'chip';
  }
</script>

<section>
  <div class="section-label mb-3">Horizon views</div>
  <table class="dense-table">
    <thead>
      <tr>
        <th class="w-24">Horizon</th>
        <th class="w-28">View</th>
        <th class="w-32">Levels</th>
        <th>Notes</th>
      </tr>
    </thead>
    <tbody>
      {#each rows as r}
        {@const v = views[r.key]}
        <tr>
          <td>
            <div class="font-semibold">{r.label}</div>
            <div class="text-2xs text-ink-mute">{r.sub}</div>
          </td>
          <td><span class="chip {viewChip(v.view)}">{v.view}</span></td>
          <td class="num text-xs">
            {#if v.entry !== undefined}
              <span class="text-ink-mute">entry</span> ${fmtPrice(v.entry)}<br />
            {/if}
            {#if v.entry_zone}
              <span class="text-ink-mute">zone</span> ${fmtPrice(v.entry_zone[0])}–${fmtPrice(v.entry_zone[1])}<br />
            {/if}
            {#if v.stop !== undefined}
              <span class="text-ink-mute">stop</span> <span class="down">${fmtPrice(v.stop)}</span><br />
            {/if}
            {#if v.target !== undefined}
              <span class="text-ink-mute">target</span> <span class="up">${fmtPrice(v.target)}</span>
            {/if}
          </td>
          <td class="text-ink-2">{v.notes}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</section>
