<script lang="ts">
  import type { ResearchReport } from '$lib/types';
  let { report }: { report: ResearchReport } = $props();

  // Inline markdown — bold (**x**) only; everything else escaped.
  function md(s: string): string {
    return s
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>');
  }
</script>

<section>
  <div class="section-label mb-3">Thesis</div>
  <p class="text-md leading-relaxed mb-5">{report.thesis}</p>

  <div class="space-y-4">
    {#each report.thesis_pillars as pillar, i}
      <div class="flex gap-3 items-start">
        <span class="font-mono text-2xs text-ink-mute mt-0.5 w-6 text-right">{(i + 1).toString().padStart(2, '0')}</span>
        <div class="flex-1">
          <div class="flex items-baseline gap-2 mb-1">
            <h3 class="text-md font-semibold text-ink">{pillar.title}</h3>
            {#if pillar.citations?.length}
              {#each pillar.citations as n}
                <a class="cite" href={`#src-${n}`}>{n}</a>
              {/each}
            {/if}
          </div>
          <p class="text-sm text-ink-2 prose-ink">{@html md(pillar.body)}</p>
        </div>
      </div>
    {/each}
  </div>
</section>
