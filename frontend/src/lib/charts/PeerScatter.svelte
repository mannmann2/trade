<script lang="ts">
  interface Peer { ticker: string; mcap_b: number | null; pe_fwd: number | null; ps_ttm?: number | null; gm_pct?: number | null; perf_1m_pct?: number | null; rev_growth_pct?: number | null; [k: string]: any }
  interface Props {
    peers: Peer[];
    xKey?: string;
    yKey?: string;
    focus?: string;
    width?: number;
    height?: number;
    xLabel?: string;
    yLabel?: string;
  }
  let { peers, xKey = 'rev_growth_pct', yKey = 'pe_fwd', focus, width = 360, height = 220, xLabel = 'Rev growth %', yLabel = 'PE fwd' }: Props = $props();
  const padL = 36, padR = 10, padT = 10, padB = 24;
  let innerW = $derived(width - padL - padR);
  let innerH = $derived(height - padT - padB);

  const extent = (arr: number[]): [number, number] => {
    let mn = Infinity, mx = -Infinity;
    for (const v of arr) { if (v < mn) mn = v; if (v > mx) mx = v; }
    return [mn, mx];
  };
  let xs = $derived(peers.map(p => +(p[xKey] ?? 0)));
  let ys = $derived(peers.map(p => +(p[yKey] ?? 0)));
  let xRange = $derived(extent(xs));
  let yRange = $derived(extent(ys));
  let xpad = $derived((xRange[1] - xRange[0]) * 0.1 || 1);
  let ypad = $derived((yRange[1] - yRange[0]) * 0.1 || 1);
  const x = (v: number) => ((v - (xRange[0] - xpad)) / ((xRange[1] + xpad) - (xRange[0] - xpad))) * innerW;
  const y = (v: number) => innerH - ((v - (yRange[0] - ypad)) / ((yRange[1] + ypad) - (yRange[0] - ypad))) * innerH;
</script>

<svg width="100%" viewBox="0 0 {width} {height}" style="display:block">
  <line x1={padL} x2={width - padR} y1={padT + innerH} y2={padT + innerH} stroke="var(--rule)" />
  <line x1={padL} x2={padL} y1={padT} y2={padT + innerH} stroke="var(--rule)" />
  {#each [0, 0.5, 1] as t, i}
    {@const v = (yRange[0] - ypad) + ((yRange[1] + ypad) - (yRange[0] - ypad)) * (1 - t)}
    <line x1={padL} x2={width - padR} y1={padT + innerH * t} y2={padT + innerH * t} stroke="var(--rule)" stroke-dasharray="2 3" opacity="0.5" />
    <text x={padL - 4} y={padT + innerH * t + 3} text-anchor="end" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)">{v.toFixed(0)}</text>
  {/each}
  {#each [0, 0.5, 1] as t, i}
    {@const v = (xRange[0] - xpad) + ((xRange[1] + xpad) - (xRange[0] - xpad)) * t}
    <text x={padL + innerW * t} y={height - 8} text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)">{v.toFixed(0)}</text>
  {/each}
  <text x={padL + innerW / 2} y={height} text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)">{xLabel}</text>
  <text x="6" y={padT + innerH / 2} text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)" transform="rotate(-90 6 {padT + innerH / 2})">{yLabel}</text>
  {#each peers as p, i}
    {@const isFocus = p.ticker === focus}
    {@const cx = padL + x(+(p[xKey] ?? 0))}
    {@const cy = padT + y(+(p[yKey] ?? 0))}
    {@const r = Math.max(3, Math.min(14, Math.sqrt(p.mcap_b ?? 1) * 0.35))}
    <circle {cx} {cy} {r}
      fill={isFocus ? 'var(--accent)' : 'var(--ink-2)'}
      opacity={isFocus ? 0.7 : 0.35}
      stroke={isFocus ? 'var(--accent)' : 'var(--ink-mute)'}
      stroke-width={isFocus ? 1.2 : 0.5} />
    <text x={cx} y={cy + r + 9} text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace"
      fill={isFocus ? 'var(--accent)' : 'var(--ink-2)'} font-weight={isFocus ? 700 : 500}>
      {p.ticker}
    </text>
  {/each}
</svg>
