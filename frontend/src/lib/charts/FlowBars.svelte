<script lang="ts">
  interface Props {
    rows: Record<string, any>[];
    valueKey?: string;
    labelKey?: string;
    color?: string;
    max?: number;
  }
  let { rows, valueKey = 'delta_value_m', labelKey = 'fund_name', color, max }: Props = $props();
  let computedMax = $derived(max ?? Math.max(...rows.map(r => Math.abs(+(r[valueKey] ?? 0)))));
</script>

<div class="space-y-1">
  {#each rows as r, i}
    {@const v = +(r[valueKey] ?? 0)}
    {@const pct = Math.abs(v) / (computedMax || 1) * 100}
    {@const c = color || (v >= 0 ? 'var(--positive)' : 'var(--negative)')}
    <div class="flex items-center gap-2 text-[11px]">
      <div class="w-40 truncate" style="color:var(--ink-2)">{r[labelKey]}</div>
      <div class="flex-1 h-3 relative" style="background:var(--paper-3)">
        <div class="absolute top-0 bottom-0" style="width:{pct}%;background:{c};opacity:0.75"></div>
      </div>
      <div class="w-20 text-right font-mono" style="color:{c}">
        {v >= 0 ? '+' : ''}{Math.abs(v) >= 1000 ? (v / 1000).toFixed(2) + 'B' : v.toFixed(0) + 'M'}
      </div>
    </div>
  {/each}
</div>
