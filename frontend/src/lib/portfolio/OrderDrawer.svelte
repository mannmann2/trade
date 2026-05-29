<script lang="ts">
  import { onDestroy } from 'svelte';
  import { t212 } from '$lib/api';
  import { fmtPct, fmtMoney } from '$lib/fmt';
  import type { T212Position } from '$lib/types';

  interface Props {
    initialTicker: string;
    positions: T212Position[];
    cash: number;
    onClose: () => void;
    onSubmitted: () => void;
  }
  let { initialTicker, positions, cash, onClose, onSubmitted }: Props = $props();

  let ticker = $state(initialTicker || '');
  let side = $state<'buy' | 'sell'>('buy');
  let type = $state<'market' | 'limit'>('market');
  let qty = $state('');
  let limit = $state('');
  let tif = $state<'DAY' | 'GTC'>('DAY');
  let step = $state<1 | 2 | 3>(1);
  let pw = $state('');
  let countdown = $state(0);
  let countdownId: ReturnType<typeof setInterval> | null = null;
  let submitting = $state(false);
  let submitError = $state('');

  let existing = $derived(positions.find(p => p.ticker.split('_')[0] === ticker.toUpperCase()));
  let lastPrice = $derived(existing?.currentPrice ?? 0);
  let refPrice = $derived(type === 'limit' && limit ? parseFloat(limit) : lastPrice);
  let signedQty = $derived(qty ? (side === 'buy' ? 1 : -1) * parseFloat(qty) : 0);
  let notional = $derived(qty ? parseFloat(qty) * refPrice : 0);
  let cashAfter = $derived(side === 'buy' ? cash - notional : cash + notional);
  let canProceed = $derived(!!ticker && !!qty && parseFloat(qty) > 0 && (type === 'market' || (!!limit && parseFloat(limit) > 0)));

  function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose(); }

  function startCountdown() {
    submitError = '';
    countdown = 3;
    countdownId = setInterval(async () => {
      countdown--;
      if (countdown <= 0) {
        if (countdownId) clearInterval(countdownId);
        countdownId = null;
        await submit();
      }
    }, 1000);
  }
  function cancelCountdown() {
    if (countdownId) clearInterval(countdownId);
    countdownId = null;
    countdown = 0;
    step = 1;
  }
  async function submit() {
    submitting = true; submitError = '';
    try {
      if (type === 'market') {
        await t212.placeMarket(ticker.toUpperCase(), signedQty);
      } else {
        await t212.placeLimit(ticker.toUpperCase(), signedQty, parseFloat(limit), tif);
      }
      step = 3;
      onSubmitted();
      setTimeout(onClose, 1500);
    } catch (e: any) {
      submitError = e?.body?.detail ?? e?.body?.message ?? String(e?.message ?? e);
      step = 2;
    } finally { submitting = false; }
  }
  onDestroy(() => { if (countdownId) clearInterval(countdownId); });
</script>

<svelte:window onkeydown={onKey} />

<div class="fixed inset-0 z-40" style="background:rgba(0,0,0,0.4)" onclick={onClose} role="presentation"></div>
<aside class="fixed top-0 right-0 bottom-0 z-50 w-full sm:w-[440px] max-w-full flex flex-col"
  style="background:var(--paper);border-left:1px solid var(--rule);box-shadow:-20px 0 40px rgba(0,0,0,0.4)">

  <div class="px-5 py-4 flex items-center justify-between" style="border-bottom:1px solid var(--rule)">
    <div class="flex items-center gap-3">
      <span class="text-[11px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">Place order</span>
      <span class="chip" style="color:var(--negative);border-color:rgba(239,68,68,0.5);background:rgba(239,68,68,0.10)">live</span>
    </div>
    <button onclick={onClose} class="text-[18px]" style="color:var(--ink-mute)">×</button>
  </div>

  <div class="px-5 py-2 flex items-center gap-2" style="border-bottom:1px solid var(--rule)">
    {#each ['Entry', 'Confirm', 'Submitted'] as s, i}
      <div class="flex items-center gap-2">
        <span class="w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-mono"
          style="background:{step > i ? 'var(--accent)' : 'var(--paper-3)'};color:{step > i ? 'var(--paper)' : 'var(--ink-mute)'};border:1px solid {step === i + 1 ? 'var(--accent)' : 'var(--rule)'}">{step > i + 1 ? '✓' : i + 1}</span>
        <span class="text-[10px] font-mono uppercase" style="color:{step >= i + 1 ? 'var(--ink)' : 'var(--ink-mute)'}">{s}</span>
        {#if i < 2}<span class="mx-1" style="color:var(--ink-mute)">—</span>{/if}
      </div>
    {/each}
  </div>

  <div class="flex-1 overflow-y-auto px-5 py-4 space-y-4">
    {#if step === 1}
      <div>
        <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Ticker</label>
        <input type="text" value={ticker} oninput={(e) => ticker = (e.currentTarget as HTMLInputElement).value.toUpperCase()} placeholder="NVDA" class="input !font-mono !font-bold !text-[16px]" />
      </div>
      <div>
        <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Side</label>
        <div class="grid grid-cols-2 gap-2">
          {#each ['buy', 'sell'] as s}
            <button onclick={() => side = s as any}
              class="py-2 text-[12px] font-semibold uppercase tracking-wider rounded"
              style="background:{side === s ? (s === 'buy' ? 'rgba(34,197,94,0.12)' : 'rgba(239,68,68,0.12)') : 'var(--paper-2)'};color:{side === s ? (s === 'buy' ? 'var(--positive)' : 'var(--negative)') : 'var(--ink-2)'};border:1px solid {side === s ? (s === 'buy' ? 'rgba(34,197,94,0.6)' : 'rgba(239,68,68,0.6)') : 'var(--rule)'}">{s}</button>
          {/each}
        </div>
      </div>
      <div>
        <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Type</label>
        <div class="grid grid-cols-2 gap-2">
          {#each ['market', 'limit'] as t}
            <button onclick={() => type = t as any} class="py-1.5 text-[11px] font-medium uppercase rounded"
              style="background:{type === t ? 'var(--paper-3)' : 'var(--paper-2)'};color:{type === t ? 'var(--ink)' : 'var(--ink-2)'};border:1px solid var(--rule)">{t}</button>
          {/each}
        </div>
      </div>
      <div>
        <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Quantity</label>
        <input type="number" bind:value={qty} placeholder="0" class="input !font-mono !text-[14px]" />
      </div>
      {#if type === 'limit'}
        <div>
          <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">Limit price{lastPrice > 0 ? ` (last $${lastPrice.toFixed(2)})` : ''}</label>
          <input type="number" bind:value={limit} placeholder={lastPrice > 0 ? lastPrice.toFixed(2) : ''} class="input !font-mono !text-[14px]" />
        </div>
        <div>
          <label class="block text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--ink-mute)">TIF</label>
          <div class="inline-flex rounded" style="border:1px solid var(--rule)">
            {#each ['DAY', 'GTC'] as t}
              <button onclick={() => tif = t as any} class="px-3 py-1 text-[11px] uppercase font-mono"
                style="background:{tif === t ? 'var(--paper-3)' : 'transparent'};color:{tif === t ? 'var(--ink)' : 'var(--ink-2)'}">{t}</button>
            {/each}
          </div>
        </div>
      {/if}
    {/if}

    {#if step >= 2}
      <div class="space-y-3">
        {#snippet row(label: string, value: string, color?: string, mono = false, bold = false)}
          <div class="flex items-baseline justify-between">
            <span class="text-[10px] font-mono uppercase tracking-wider" style="color:var(--ink-mute)">{label}</span>
            <span class="text-[13px] {mono ? 'font-mono' : ''} {bold ? 'font-semibold' : ''}" style="color:{color ?? 'var(--ink)'}">{value}</span>
          </div>
        {/snippet}
        {@render row('Ticker', ticker, undefined, true, true)}
        {@render row('Side', side.toUpperCase(), side === 'buy' ? 'var(--positive)' : 'var(--negative)', false, true)}
        {@render row('Type / Qty', `${type} · ${qty} sh`)}
        {#if type === 'limit'}{@render row('Limit @', `$${parseFloat(limit).toFixed(2)} · ${tif}`)}{/if}
        {@render row('Est. notional', fmtMoney(notional), undefined, true, true)}
        {@render row('Cash after', fmtMoney(cashAfter), cashAfter < 0 ? 'var(--negative)' : 'var(--ink)', true)}

        <div style="border-top:1px solid var(--rule)" class="pt-3">
          <div class="text-[10px] font-mono uppercase tracking-wider mb-2" style="color:var(--ink-mute)">Existing position</div>
          {#if existing}
            {@const pnlPct = existing.costGbp > 0 ? (existing.ppl / existing.costGbp) * 100 : 0}
            <div class="grid grid-cols-3 gap-3">
              <div>
                <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Qty</div>
                <div class="font-mono text-[13px]">{existing.quantity}</div>
              </div>
              <div>
                <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">Avg</div>
                <div class="font-mono text-[13px]">{existing.averagePrice.toFixed(2)} {existing.currency}</div>
              </div>
              <div>
                <div class="text-[9px] font-mono uppercase" style="color:var(--ink-mute)">PnL %</div>
                <div class="font-mono text-[13px]" style="color:{pnlPct >= 0 ? 'var(--positive)' : 'var(--negative)'}">{fmtPct(pnlPct)}</div>
              </div>
            </div>
          {:else}
            <div class="text-[11px] italic" style="color:var(--ink-mute)">no existing position in {ticker}</div>
          {/if}
        </div>

        <div class="mt-2" style="border-top:1px solid var(--rule)">
          <div class="mt-3 p-2.5 flex items-start gap-2" style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.4)">
            <span style="color:var(--negative)">⚠</span>
            <div class="flex-1">
              <div class="text-[11px] font-semibold" style="color:var(--negative)">Live order — re-type password</div>
              <input type="password" bind:value={pw} class="input !py-1 !text-[12px] mt-1.5" placeholder="password" />
            </div>
          </div>
        </div>

        {#if step === 2 && countdown > 0}
          <div class="p-3 text-center" style="background:var(--paper-2);border:1px solid var(--accent)">
            <div class="text-[10px] font-mono uppercase tracking-wider mb-1" style="color:var(--accent)">Submitting in</div>
            <div class="text-[40px] font-mono font-semibold" style="color:var(--accent)">{countdown}</div>
            <button onclick={cancelCountdown} class="mt-1 text-[11px] hover:underline" style="color:var(--ink-2)">cancel</button>
          </div>
        {/if}
        {#if submitError}
          <div class="p-2 text-[11px]" style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.4);color:var(--negative)">{submitError}</div>
        {/if}
      </div>
    {/if}

    {#if step === 3}
      <div class="text-center py-10">
        <div class="text-[40px] mb-2" style="color:var(--positive)">✓</div>
        <div class="text-[14px] font-semibold">Order submitted</div>
        <div class="text-[11px] mt-1" style="color:var(--ink-mute)">logged to t212_orders</div>
      </div>
    {/if}
  </div>

  <div class="px-5 py-3 flex items-center gap-2" style="border-top:1px solid var(--rule)">
    {#if step === 1}
      <button onclick={onClose} class="btn flex-1 justify-center">Cancel</button>
      <button onclick={() => step = 2} disabled={!canProceed} class="btn btn-accent flex-1 justify-center" style:opacity={canProceed ? 1 : 0.5}>Review →</button>
    {:else if step === 2 && countdown === 0 && !submitting}
      <button onclick={() => step = 1} class="btn flex-1 justify-center">← Back</button>
      <button onclick={startCountdown} disabled={pw.length < 4}
        class="btn flex-1 justify-center"
        style="background:{side === 'buy' ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)'};border:1px solid {side === 'buy' ? 'rgba(34,197,94,0.5)' : 'rgba(239,68,68,0.5)'};color:{side === 'buy' ? 'var(--positive)' : 'var(--negative)'}">
        Submit {side.toUpperCase()} {qty} {ticker} →
      </button>
    {/if}
    {#if submitting}<div class="flex-1 text-center text-[11px]" style="color:var(--ink-mute)">submitting…</div>{/if}
  </div>
</aside>
