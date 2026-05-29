<script lang="ts">
  import type { ResearchDayMeta } from '$lib/types';
  import { fmtDate, daysAgo } from '$lib/fmt';
  let { days, current, onSelect }: {
    days: ResearchDayMeta[];
    current: string | null;              // "date|ticker" key of the open report
    onSelect: (date: string, ticker: string) => void;
  } = $props();
</script>

<aside class="w-full lg:w-56 shrink-0 self-start lg:sticky lg:top-[120px]">
  <div class="section-label mb-3">Archive</div>
  <div class="space-y-0.5 max-h-[50vh] lg:max-h-[calc(100vh-180px)] overflow-y-auto pr-1">
    {#each days as d}
      <button
        class="w-full text-left px-2 py-1.5 rounded text-xs flex items-baseline gap-2
               {`${d.date}|${d.ticker}` === current ? 'bg-accent-soft text-ink' : 'hover:bg-paper-2 text-ink-2'}"
        onclick={() => onSelect(d.date, d.ticker)}
      >
        <span class="font-mono text-2xs w-12 text-ink-mute">{fmtDate(d.date, 'short')}</span>
        <span class="font-mono font-semibold">{d.ticker}</span>
        {#if d.status === 'pending'}
          <span class="chip chip-warning ml-auto !text-[8px]">pending</span>
        {:else if d.status === 'failed'}
          <span class="chip chip-negative ml-auto !text-[8px]">failed</span>
        {/if}
      </button>
    {/each}
    {#if !days.length}
      <div class="text-xs text-ink-mute p-2">No reports yet.</div>
    {/if}
  </div>
</aside>
