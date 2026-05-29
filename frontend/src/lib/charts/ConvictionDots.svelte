<script lang="ts">
  interface Props { value: number; max?: number }
  let { value, max = 5 }: Props = $props();
</script>

<span class="inline-flex gap-[3px] align-middle">
  {#each Array.from({ length: max }) as _, i}
    <span class="inline-block w-1.5 h-1.5 rounded-full"
          style="background:{i < value ? 'var(--accent)' : 'var(--paper-3)'};border:{i < value ? 'none' : '1px solid var(--rule)'}"></span>
  {/each}
</span>
