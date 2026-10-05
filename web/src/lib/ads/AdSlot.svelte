<script lang="ts">
  // Keeps the network swappable (spec: "The lib/ads/ component keeps the
  // network swappable"). No real AdSense publisher ID exists yet -- that's
  // an account/business decision, not something to fabricate -- so this
  // renders a neutral placeholder until VITE_ADSENSE_CLIENT is configured.
  // Loads after mount (never blocks first paint), and only once consent
  // has been given.
  import { onMount } from 'svelte';
  import { adsAreOn, CONSENT_EVENT, getConsent } from './consent';

  let { slot = 'default', variant = 'banner' }: { slot?: string; variant?: 'banner' | 'side' } = $props();

  let ready = $state(false);
  const adsenseClient = import.meta.env.VITE_ADSENSE_CLIENT as string | undefined;

  onMount(() => {
    let timer: number | undefined;
    const stop = () => {
      if (timer === undefined) return;
      if (typeof cancelIdleCallback === 'function') cancelIdleCallback(timer);
      clearTimeout(timer);
      timer = undefined;
    };
    const sync = () => {
      stop();
      if (getConsent() !== 'accepted') {
        ready = false; // declined (or asked again): no ad stays on screen
        return;
      }
      // Defer past first paint/puzzle render, same as a real ad script would be.
      timer =
        typeof requestIdleCallback === 'function'
          ? requestIdleCallback(() => (ready = true))
          : (setTimeout(() => (ready = true), 0) as unknown as number);
    };
    sync();
    window.addEventListener(CONSENT_EVENT, sync);
    return () => {
      stop();
      window.removeEventListener(CONSENT_EVENT, sync);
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
