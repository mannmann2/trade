<script lang="ts">
  import type { NewsItem } from '$lib/types';
  import { fmtDate } from '$lib/fmt';
  let { news }: { news: NewsItem[] } = $props();

  function dot(s: NewsItem['sentiment']): string {
    return s === 'positive' ? 'bg-positive' : s === 'negative' ? 'bg-negative' : 'bg-ink-mute';
  }
</script>

<section>
  <div class="section-label mb-3">News flow — last 14 days</div>
  <ul class="space-y-2">
    {#each news as n}
      <li class="flex gap-3 items-baseline text-sm">
        <span class={`w-1.5 h-1.5 rounded-full ${dot(n.sentiment)} shrink-0 mt-1.5`}></span>
        <span class="num font-mono text-xs text-ink-mute w-12 shrink-0">{fmtDate(n.date, 'short')}</span>
        <div class="flex-1">
          {#if n.url}
            <a class="text-ink hover:text-accent" href={n.url} target="_blank" rel="noreferrer">{n.headline}</a>
          {:else}
            <span class="text-ink">{n.headline}</span>
          {/if}
          {#if n.source}<span class="text-2xs text-ink-mute ml-2">[{n.source}]</span>{/if}
          {#if n.tldr}<div class="text-xs text-ink-2 mt-0.5">{n.tldr}</div>{/if}
        </div>
      </li>
    {/each}
  </ul>
</section>
