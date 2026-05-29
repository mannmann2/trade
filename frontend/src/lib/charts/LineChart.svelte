<script lang="ts">
  interface Marker { value: number; label: string; color?: string; dash?: string }
  interface Props {
    data: number[];
    width?: number;
    height?: number;
    color?: string;
    markers?: Marker[];
    yTicks?: number;
    xTicks?: number;
    fmt?: (v: number) => string;
  }
  let { data, width = 720, height = 220, color = 'var(--accent)', markers = [], yTicks = 4, xTicks = 6, fmt = (v: number) => v.toFixed(0) }: Props = $props();

  const padL = 36, padR = 12, padT = 10, padB = 22;
  let innerW = $derived(width - padL - padR);
  let innerH = $derived(height - padT - padB);

  const extent = (arr: number[]): [number, number] => {
    let mn = Infinity, mx = -Infinity;
    for (const v of arr) { if (v < mn) mn = v; if (v > mx) mx = v; }
    return [mn, mx];
  };

  let chartData = $derived.by(() => {
    if (!data || !data.length) return { path: '', area: '', mn: 0, mx: 1 };
    const [emn, emx] = extent(data);
    const yPad = (emx - emn) * 0.05;
    const mn = emn - yPad, mx = emx + yPad;
    const range = mx - mn || 1;
    const stepX = innerW / (data.length - 1);
    const pts = data.map((v, i) => [i * stepX, innerH * (1 - (v - mn) / range)] as [number, number]);
    const p = pts.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(2)},${y.toFixed(2)}`).join(' ');
    const a = `${p} L${pts[pts.length - 1][0]},${innerH} L${pts[0][0]},${innerH} Z`;
    return { path: p, area: a, mn, mx };
  });

  let yTickVals = $derived.by(() => {
    const arr: number[] = [];
    for (let i = 0; i <= yTicks; i++) arr.push(chartData.mn + (chartData.mx - chartData.mn) * (i / yTicks));
    return arr;
  });

  let xTickLabels = $derived.by(() => {
    const months = ['Jun','Jul','Aug','Sep','Oct','Nov','Dec','Jan','Feb','Mar','Apr','May'];
    const arr: { pos: number; label: string }[] = [];
    for (let i = 0; i < xTicks; i++) {
      const pos = i / (xTicks - 1);
      arr.push({ pos, label: months[Math.floor(pos * (months.length - 1))] });
    }
    return arr;
  });
</script>

<svg width="100%" viewBox="0 0 {width} {height}" preserveAspectRatio="none" style="display:block">
  {#each yTickVals as v, i}
    {@const y = padT + innerH * (1 - (v - chartData.mn) / (chartData.mx - chartData.mn || 1))}
    <line x1={padL} x2={width - padR} y1={y} y2={y} stroke="var(--rule)" stroke-width="1" shape-rendering="crispEdges" />
    <text x={padL - 6} y={y + 3} text-anchor="end" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)">{fmt(v)}</text>
  {/each}
  {#each xTickLabels as t, i}
    {@const x = padL + innerW * t.pos}
    <text x={x} y={height - 6} text-anchor="middle" font-size="9" font-family="JetBrains Mono, monospace" fill="var(--ink-mute)">{t.label}</text>
  {/each}
  <g transform="translate({padL},{padT})">
    <path d={chartData.area} fill={color} opacity="0.08" />
    <path d={chartData.path} fill="none" stroke={color} stroke-width="1.4" stroke-linejoin="round" />
    {#each markers as m, i}
      {@const y = innerH * (1 - (m.value - chartData.mn) / (chartData.mx - chartData.mn || 1))}
      <line x1="0" x2={innerW} y1={y} y2={y} stroke={m.color || 'var(--ink-mute)'} stroke-width="0.8" stroke-dasharray={m.dash || '3 3'} opacity="0.7" />
      <text x={innerW - 4} y={y - 3} text-anchor="end" font-size="9" font-family="JetBrains Mono, monospace" fill={m.color || 'var(--ink-mute)'}>{m.label}</text>
    {/each}
  </g>
</svg>
