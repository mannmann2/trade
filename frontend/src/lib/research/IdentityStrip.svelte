<script lang="ts">
  import type { ResearchReport } from '$lib/types';
  import { fmtPrice, fmtPct, fmtMcap, fmtNum, fmtDate, deltaClass } from '$lib/fmt';
  let { report }: { report: ResearchReport } = $props();

  const idn      = $derived(report.identity);
  const stance   = $derived(report.stance);
  const pt       = $derived(stance.price_target_12m);
  const implied  = $derived(idn.price ? (pt / idn.price - 1) * 100 : null);
  const ratingChip = $derived(
    stance.rating === 'overweight' ? 'chip-positive'
    : stance.rating === 'underweight' ? 'chip-negative'
    : 'chip-accent'
  );
  const convictionBars = $derived('▮'.repeat(stance.conviction) + '▱'.repeat(5 - stance.conviction));
</script>

<section class="sticky-strip px-6 py-3">
  <div class="max-w-[1400px] mx-auto flex items-baseline gap-6 flex-wrap">
    <!-- ticker + name -->
    <div class="flex items-baseline gap-3">
      <span class="font-mono font-bold text-2xl tracking-tight">{report.ticker}</span>
      <span class="text-ink-2 text-sm">{report.name ?? ''}</span>
      <span class="text-ink-mute text-xs">· {report.sector ?? ''} / {report.industry ?? ''}</span>
    </div>

    <!-- stance chips -->
    <div class="flex items-center gap-2">
      <span class="chip {ratingChip}">{stance.rating}</span>
      <span class="chip">{stance.horizon}</span>
      <span class="font-mono text-xs text-ink-2" title="conviction {stance.conviction}/5">{convictionBars}</span>
    </div>

    <div class="ml-auto flex items-baseline gap-5 font-mono text-sm">
      <!-- price + change -->
      <div class="flex items-baseline gap-2">
        <span class="text-lg font-semibold">${fmtPrice(idn.price)}</span>
        <span class={deltaClass(idn.change_1d_pct)}>{fmtPct(idn.change_1d_pct)}</span>
      </div>
      <span class="text-ink-mute text-xs">1M</span>
      <span class={`${deltaClass(idn.change_1m_pct)} text-xs`}>{fmtPct(idn.change_1m_pct)}</span>
      <span class="text-ink-mute text-xs">YTD</span>
      <span class={`${deltaClass(idn.change_ytd_pct)} text-xs`}>{fmtPct(idn.change_ytd_pct)}</span>
      <span class="text-ink-mute text-xs">52W</span>
      <span class="text-xs">${fmtPrice(idn.low_52w)}–${fmtPrice(idn.high_52w)}</span>
    </div>
  </div>

  <div class="max-w-[1400px] mx-auto mt-2 flex items-center gap-6 text-xs font-mono text-ink-2 flex-wrap">
    <span><span class="text-ink-mute">MCap</span> {fmtMcap(idn.market_cap_b)}</span>
    <span><span class="text-ink-mute">ADV</span> ${fmtNum(idn.adv_30d_m, 0)}M</span>
    <span><span class="text-ink-mute">β</span> {idn.beta ?? '—'}</span>
    <span><span class="text-ink-mute">SI%</span> {fmtPct(idn.short_interest_pct, 1, false)}</span>
    <span><span class="text-ink-mute">Next ER</span> {fmtDate(idn.next_earnings, 'long')}</span>
    <span class="ml-auto">
      <span class="text-ink-mute">12m PT</span>
      <span class="text-accent font-semibold">${fmtPrice(pt)}</span>
      <span class={deltaClass(implied)}>({fmtPct(implied)})</span>
    </span>
  </div>
</section>
