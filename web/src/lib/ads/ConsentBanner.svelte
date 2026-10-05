<script lang="ts">
  import { onMount } from 'svelte';
  import { adsAreOn, CONSENT_EVENT, getConsent, setConsent, type ConsentChoice } from './consent';

  let choice = $state<ConsentChoice | null>(getConsent());

  function choose(c: ConsentChoice) {
    setConsent(c); // announces the change, which updates `choice` below
  }

  onMount(() => {
    const sync = () => (choice = getConsent());
    window.addEventListener(CONSENT_EVENT, sync);
    return () => window.removeEventListener(CONSENT_EVENT, sync);
  });
</script>

{#if adsAreOn() && choice === null}
  <div class="banner" role="dialog" aria-label="Cookie and ad consent">
    <p>
      Yearth shows ads to stay free. We'd like your consent to use cookies for ad personalization.
    </p>
    <div class="actions">
      <button onclick={() => choose('declined')}>Decline</button>
      <button class="primary" onclick={() => choose('accepted')}>Accept</button>
    </div>
  </div>
{/if}

<style>
  .banner {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 100;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.75rem 1.25rem;
    background: var(--panel);
    border-top: 1px solid var(--border);
    color: var(--text);
  }
  p {
    margin: 0;
    font-size: 0.85rem;
    max-width: 40rem;
  }
  .actions {
    display: flex;
    gap: 0.5rem;
    flex-shrink: 0;
  }
  button {
    font: inherit;
    padding: 0.4rem 1rem;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }
  button.primary {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
    border-color: var(--text);
  }
</style>
