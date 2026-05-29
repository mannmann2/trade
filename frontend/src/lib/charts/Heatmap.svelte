<script lang="ts">
  interface Props {
    tickers: string[];
    weeks: number;
    grid: Record<string, number[]>;
    activeTicker?: string;
    onTickerClick?: (ticker: string) => void;
  }
  let { tickers, weeks, grid, activeTicker = '', onTickerClick }: Props = $props();

  const LABEL_W = 80;
  const GAP     = 2;

  let containerW = $state(0);

  // Fill the full container width; minimum cell size of 10px
  let cellW = $derived(
    containerW > LABEL_W
      ? Math.max(10, Math.floor((containerW - LABEL_W - weeks * GAP) / weeks))
      : 16
  );
  let cellH = $derived(Math.max(12, Math.round(cellW * 0.52)));

  let mx = $derived.by(() => {
    let m = 0;
    for (const t of tickers) for (const v of grid[t]) if (v > m) m = v;
    return m;
  });

  let W = $derived(weeks * (cellW + GAP) + LABEL_W);
  let H = $derived(tickers.length * (cellH + GAP) + 16);

  const bucketOpacity = [0.04, 0.18, 0.32, 0.55, 0.8, 1.0];
</script>

<div bind:clientWidth={containerW} style="width:100%">
  {#if containerW > 0}
    <svg width={W} height={H} style="display:block">
      {#each tickers as t, ti}
        {@const isActive = activeTicker === t}
        {@const isDimmed = !!activeTicker && !isActive}
        <!-- svelte-ignore a11y_click_events_have_key_events a11y_no_static_element_interactions -->
        <text
          x="64" y={ti * (cellH + GAP) + cellH - 2}
          text-anchor="end" font-size="12"
          font-family="JetBrains Mono, monospace"
          font-weight="700"
          fill={isActive ? 'var(--accent)' : isDimmed ? 'var(--ink-mute)' : 'var(--ink-2)'}
          style={onTickerClick ? 'cursor:pointer' : ''}
          onclick={() => onTickerClick?.(t)}
        >{t}</text>
        {#each grid[t] as v, wi}
          {@const intensity = mx ? v / mx : 0}
          {@const bucket = v === 0 ? 0 : Math.min(5, Math.floor(intensity * 5) + 1)}
          <rect
            x={LABEL_W + wi * (cellW + GAP)} y={ti * (cellH + GAP)}
            width={cellW} height={cellH} rx="1"
            fill={v === 0 ? 'var(--paper-3)' : 'var(--accent)'}
            opacity={isDimmed ? bucketOpacity[bucket] * 0.3 : bucketOpacity[bucket]}
            stroke="var(--paper)" stroke-width="0.5"
          >
            <title>{t} W-{weeks - wi}: {v} trades</title>
          </rect>
        {/each}
      {/each}
      {#each Array.from({ length: weeks }) as _, wi}
        {#if wi % 4 === 0 || wi === weeks - 1}
          <text
            x={LABEL_W + wi * (cellW + GAP) + cellW / 2}
            y={H - 2}
            text-anchor="middle" font-size="8"
            font-family="JetBrains Mono, monospace"
            fill="var(--ink-mute)"
          >{wi === weeks - 1 ? 'now' : `-${weeks - 1 - wi}w`}</text>
        {/if}
      {/each}
    </svg>
  {/if}
</div>
