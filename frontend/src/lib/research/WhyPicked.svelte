<script lang="ts">
  import type { WhyPicked } from '$lib/types';
  import { fmtDate, daysAgo } from '$lib/fmt';
  let { wp }: { wp: WhyPicked } = $props();
  let expanded = $state(false);
</script>

<section class="border hairline rounded bg-paper-2 p-4">
  <div class="flex items-baseline gap-3 mb-2">
    <span class="section-label">Why this name</span>
    {#if wp.score !== null && wp.score !== undefined}
      <span class="text-2xs font-mono text-accent">picker score {wp.score}</span>
    {/if}
    <button class="ml-auto text-2xs text-ink-mute hover:text-ink-2" onclick={() => (expanded = !expanded)}>
      {expanded ? 'hide trades ▴' : 'show trades ▾'}
    </button>
  </div>
  <p class="text-sm text-ink-2">{wp.summary}</p>

  {#if expanded && wp.trades.length}
    <table class="dense-table mt-3">
      <thead>
        <tr>
          <th>Politician</th>
          <th>P</th>
          <th>Ch</th>
          <th>State</th>
          <th>Side</th>
          <th class="right">Size</th>
          <th class="right">Traded</th>
          <th class="right">Filed</th>
          <th class="right">Lag</th>
          <th>Owner</th>
        </tr>
      </thead>
      <tbody>
        {#each wp.trades as t}
          <tr>
            <td class="text-ink">{t.full_name}</td>
            <td class={t.party === 'Democrat' ? 'text-[#5d8ad6]' : t.party === 'Republican' ? 'text-[#d65d5d]' : 'mute'}>
              {t.party?.[0] ?? '—'}
            </td>
            <td class="mute">{t.chamber?.[0] ?? '—'}</td>
            <td class="mute">{t.state ?? '—'}</td>
            <td class={t.side === 'buy' ? 'up' : t.side === 'sell' ? 'down' : 'mute'}>
              {t.side?.toUpperCase() ?? ''}
            </td>
            <td class="right num">{t.amount_range ?? '—'}</td>
            <td class="right num">{fmtDate(t.traded_date, 'short')}</td>
            <td class="right num">{fmtDate(t.published_date, 'short')}</td>
            <td class="right num mute">{t.filed_lag_days ?? '—'}d</td>
            <td class="mute">{t.owner ?? '—'}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  {/if}
</section>
