<script lang="ts">
  interface Props {
    labels: string[];
    matrix: number[][];
    cellSize?: number;
    gap?: number;
  }
  let { labels, matrix, cellSize = 36, gap = 1 }: Props = $props();
  let n = $derived(labels.length);
  let W = $derived(120 + n * (cellSize + gap));
  let H = $derived(18 + n * (cellSize + gap) + 60);
</script>

<svg width="100%" viewBox="0 0 {W} {H}" style="display:block">
  {#each labels as l, j}
    <text x={120 + j * (cellSize + gap) + cellSize / 2} y="14"
          font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-2)"
          text-anchor="start" transform="rotate(-50 {120 + j * (cellSize + gap) + cellSize / 2} 14)">{l}</text>
  {/each}
  {#each labels as rl, i}
    <text x="114" y={18 + i * (cellSize + gap) + cellSize / 2 + 3}
          text-anchor="end" font-size="10" font-family="JetBrains Mono, monospace" fill="var(--ink-2)">{rl}</text>
    {#each labels as _, j}
      {@const v = matrix[i][j]}
      {@const isDiag = i === j}
      {@const opacity = isDiag ? 0.15 : Math.min(1, v / 100)}
      {@const bg = isDiag ? 'var(--ink-mute)' : 'var(--accent)'}
      <rect x={120 + j * (cellSize + gap)} y={18 + i * (cellSize + gap)}
            width={cellSize} height={cellSize}
            fill={bg} {opacity}
            stroke="var(--paper)" stroke-width="0.5">
        <title>{labels[i]} ∩ {labels[j]}: {v.toFixed(0)}%</title>
      </rect>
      {#if !isDiag && v >= 10}
        <text x={120 + j * (cellSize + gap) + cellSize / 2}
              y={18 + i * (cellSize + gap) + cellSize / 2 + 3}
              text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace"
              font-weight={v >= 50 ? 700 : 500}
              fill={v >= 50 ? 'var(--paper)' : 'var(--ink)'}>{v.toFixed(0)}</text>
      {/if}
    {/each}
  {/each}
</svg>
