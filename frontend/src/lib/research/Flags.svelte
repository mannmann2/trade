<script lang="ts">
  import type { Flag } from '$lib/types';
  let { flags }: { flags: Flag[] } = $props();

  function colorRing(sev: Flag['severity']): string {
    return sev === 'high' ? 'border-l-negative bg-negative/[0.05]'
         : sev === 'medium' ? 'border-l-warning bg-warning/[0.05]'
         : 'border-l-ink-mute bg-paper-2';
  }
  function severityChip(sev: Flag['severity']): string {
    return sev === 'high' ? 'chip-negative' : sev === 'medium' ? 'chip-warning' : 'chip';
  }
</script>

{#if flags.length}
  <section>
    <div class="section-label mb-3">Material flags</div>
    <div class="space-y-2">
      {#each flags as f}
        <div class={`border-l-2 ${colorRing(f.severity)} px-3 py-2 flex items-baseline gap-3`}>
          <span class="chip {severityChip(f.severity)}">{f.severity}</span>
          <span class="chip uppercase">{f.type}</span>
          <span class="text-sm text-ink flex-1">{f.summary}</span>
          {#if f.citations?.length}
            <span>
              {#each f.citations as n}<a class="cite" href={`#src-${n}`}>{n}</a>{/each}
            </span>
          {/if}
        </div>
      {/each}
    </div>
  </section>
{/if}
