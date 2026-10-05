<script lang="ts">
  // Keeps the network swappable (spec: "The lib/ads/ component keeps the
  // network swappable"). Until VITE_ADSENSE_CLIENT is configured this renders
  // a neutral placeholder (dev only). Mounts after first paint so an ad never
  // blocks the puzzle. Consent is not handled here: Google's certified consent
  // message does that once real ads are switched on.
  import { onMount } from 'svelte';
  import { adsAreOn } from './config';

  let { slot = 'default', variant = 'banner' }: { slot?: string; variant?: 'banner' | 'side' } = $props();

  let ready = $state(false);
  const adsenseClient = import.meta.env.VITE_ADSENSE_CLIENT as string | undefined;

  onMount(() => {
    const show = () => (ready = true);
    // Defer past first paint/puzzle render, same as a real ad script would be.
    const timer = typeof requestIdleCallback === 'function' ? requestIdleCallback(show) : setTimeout(show, 0);
    return () => {
      if (typeof cancelIdleCallback === 'function') cancelIdleCallback(timer as number);
      clearTimeout(timer as number);
    };
  });
</script>

{#if ready && adsAreOn()}
  <div class="ad-slot {variant}" data-slot={slot}>
    {#if adsenseClient}
      <!-- real network script would mount here -->
    {:else}
      <span class="placeholder">Ad space ({slot})</span>
    {/if}
  </div>
{/if}

<style>
  .ad-slot {
    min-height: 90px;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1px dashed var(--border);
    border-radius: 4px;
    color: var(--text-dim);
    font-size: 0.75rem;
  }
  .ad-slot.side {
    width: 140px;
    min-height: 250px;
    flex-shrink: 0;
    align-self: center;
    margin: 0 0.5rem;
    text-align: center;
  }
  .placeholder {
    opacity: 0.6;
  }
</style>
