<script lang="ts">
  import type { ResearchReport } from '$lib/types';
  import IdentityStrip from './IdentityStrip.svelte';
  import MacroLine from './MacroLine.svelte';
  import WhyPicked from './WhyPicked.svelte';
  import Thesis from './Thesis.svelte';
  import Scenarios from './Scenarios.svelte';
  import CatalystsRisks from './CatalystsRisks.svelte';
  import FinancialsValuation from './FinancialsValuation.svelte';
  import Peers from './Peers.svelte';
  import Ownership from './Ownership.svelte';
  import OptionsTechnicals from './OptionsTechnicals.svelte';
  import News from './News.svelte';
  import Flags from './Flags.svelte';
  import HorizonViews from './HorizonViews.svelte';
  import Sources from './Sources.svelte';

  let { report, snapshot, meta }: {
    report: ResearchReport;
    snapshot?: { model: string | null; cost_usd: number | null; generated_at: string };
    meta?: { regenerate?: () => void; regenerating?: boolean };
  } = $props();
</script>

<article class="-mx-6">
  <IdentityStrip {report} />

  <div class="px-6 max-w-[1400px] mx-auto">
    <MacroLine macro={report.macro_context} />

    <div class="border-t hairline pt-4">
      <div class="text-md text-ink leading-relaxed">{report.snapshot}</div>
      <div class="text-xs text-ink-mute mt-1.5 italic">— {report.stance.one_line}</div>
    </div>

    <div class="my-5"><WhyPicked wp={report.why_picked} /></div>

    {#if report.flags?.length}
      <div class="my-6"><Flags flags={report.flags} /></div>
    {/if}

    <div class="my-7"><Thesis {report} /></div>

    <hr class="section-rule my-7" />

    <Scenarios scenarios={report.scenarios} />

    <hr class="section-rule my-7" />

    <CatalystsRisks catalysts={report.catalysts} risks={report.risks} />

    <hr class="section-rule my-7" />

    <FinancialsValuation
      financials={report.financials}
      valuation={report.valuation}
      consensus={report.consensus}
    />

    <hr class="section-rule my-7" />

    <Peers peers={report.peers} focus={report.ticker} />

    <hr class="section-rule my-7" />

    <Ownership ownership={report.ownership} />

    <hr class="section-rule my-7" />

    <OptionsTechnicals options={report.options_flow} tech={report.technicals} />

    <hr class="section-rule my-7" />

    <News news={report.news} />

    <hr class="section-rule my-7" />

    <HorizonViews views={report.horizon_views} />

    <hr class="section-rule my-7" />

    <Sources sources={report.sources} />

    <!-- footer meta -->
    {#if snapshot}
      <footer class="mt-8 mb-4 text-2xs text-ink-mute flex items-center gap-4 font-mono">
        {#if snapshot.model}<span>model: {snapshot.model}</span>{/if}
        {#if snapshot.cost_usd !== null}<span>cost: ${snapshot.cost_usd.toFixed(4)}</span>{/if}
        <span>generated: {new Date(snapshot.generated_at).toLocaleString()}</span>
        {#if meta?.regenerate}
          <button class="btn !py-0.5 !px-2 !text-2xs ml-auto" onclick={meta.regenerate} disabled={meta.regenerating}>
            {meta.regenerating ? 'regenerating…' : '↻ regenerate with Opus'}
          </button>
        {/if}
      </footer>
    {/if}
  </div>
</article>
