<script lang="ts">
  interface Props {
    data: number[];
    width?: number;
    height?: number;
    stroke?: string;
    fill?: boolean;
    strokeWidth?: number;
    interactive?: boolean;
    fmt?: (v: number, i: number) => string;
  }
  let { data, width = 80, height = 20, stroke, fill = false, strokeWidth = 1.25, interactive = false, fmt }: Props = $props();

  let hover = $state<number | null>(null);

  const extent = (arr: number[]): [number, number] => {
    let mn = Infinity, mx = -Infinity;
    for (const v of arr) { if (v < mn) mn = v; if (v > mx) mx = v; }
    return [mn, mx];
  };

  let path = $derived.by(() => {
    if (!data || !data.length) return '';
    const [mn, mx] = extent(data);
    const range = mx - mn || 1;
    const stepX = width / (data.length - 1);
    const pad = 1.5;
    return data.map((v, i) => {
      const x = i * stepX;
      const y = pad + (height - pad * 2) * (1 - (v - mn) / range);
      return `${i === 0 ? 'M' : 'L'}${x.toFixed(2)},${y.toFixed(2)}`;
    }).join(' ');
  });

  let last = $derived(data && data.length ? data[data.length - 1] : 0);
  let first = $derived(data && data.length ? data[0] : 0);
  let up = $derived(last >= first);
  let color = $derived(stroke ?? (up ? 'var(--positive)' : 'var(--negative)'));
  let mnmx = $derived<[number, number]>(data && data.length ? extent(data) : [0, 1]);
  let stepX = $derived(width / Math.max(1, data.length - 1));
  const yOf = (v: number) => 1.5 + (height - 3) * (1 - (v - mnmx[0]) / (mnmx[1] - mnmx[0] || 1));

  function onMove(e: MouseEvent) {
    if (!interactive) return;
    const target = e.currentTarget as SVGSVGElement;
    const rect = target.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * width;
    hover = Math.max(0, Math.min(data.length - 1, Math.round(x / stepX)));
  }
</script>

<span style="position:relative;display:inline-block;vertical-align:middle">
  <svg {width} {height} viewBox="0 0 {width} {height}"
       style:display="block" style:cursor={interactive ? 'crosshair' : 'default'}
       onmousemove={onMove} onmouseleave={() => hover = null}>
    {#if fill}
      <path d="{path} L{width},{height} L0,{height} Z" fill={color} opacity="0.12" />
    {/if}
    <path d={path} fill="none" stroke={color} stroke-width={strokeWidth} stroke-linejoin="round" stroke-linecap="round" />
    {#if hover !== null}
      <line x1={hover * stepX} x2={hover * stepX} y1="0" y2={height} stroke="var(--ink-mute)" stroke-width="0.5" stroke-dasharray="2 2" />
      <circle cx={hover * stepX} cy={yOf(data[hover])} r="2" fill={color} stroke="var(--paper)" stroke-width="1" />
    {/if}
  </svg>
  {#if interactive && hover !== null}
    <div style="position:absolute;bottom:100%;left:{(hover / Math.max(1, data.length - 1)) * 100}%;transform:translateX(-50%);margin-bottom:4px;background:var(--paper-2);border:1px solid var(--rule);padding:2px 6px;font-size:9px;font-family:'JetBrains Mono',monospace;color:var(--ink);white-space:nowrap;pointer-events:none;z-index:10;border-radius:2px">
      {fmt ? fmt(data[hover], hover) : data[hover].toFixed(2)}
    </div>
  {/if}
</span>
