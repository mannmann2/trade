<script lang="ts">
  import type { Source } from '$lib/types';
  let { sources }: { sources: Source[] } = $props();
</script>

<section>
  <div class="section-label mb-3">Sources</div>
  <ol class="space-y-1.5">
    {#each sources as s}
      <li id={`src-${s.n}`} class="flex gap-3 items-baseline text-xs font-mono">
        <span class="text-accent w-6 text-right">[{s.n}]</span>
        <span class="text-ink flex-1">{s.title}</span>
        {#if s.url && s.url !== '#'}
          <a href={s.url} target="_blank" rel="noreferrer" class="text-ink-mute hover:text-accent">↗</a>
        {/if}
        {#if s.accessed}
          <span class="text-ink-mute">{s.accessed}</span>
        {/if}
      </li>
    {/each}
  </ol>
</section>
