<script lang="ts">
  import { nextPuzzleTime } from './puzzle';

  let {
    won,
    streak,
    onPractice,
    onDismiss,
  }: {
    won: boolean;
    /** the player's current daily streak */
    streak: number;
    onPractice?: () => void;
    onDismiss: () => void;
  } = $props();

  // worked out once: the moment is fixed, only how far away it is changes
  const target = nextPuzzleTime();
  let now = $state(Date.now());
  $effect(() => {
    const timer = setInterval(() => (now = Date.now()), 1000);
    return () => clearInterval(timer);
  });

  const left = $derived(Math.max(0, Math.ceil((target - now) / 1000)));
  const clock = $derived(
    [Math.floor(left / 3600), Math.floor((left % 3600) / 60), left % 60].map((n) => String(n).padStart(2, '0')).join(':'),
  );
  // the timer is read out once a minute, not every second
  const spoken = $derived(`${Math.floor(left / 3600)} hours ${Math.floor((left % 3600) / 60)} minutes`);

  const comeBack = $derived(
    !won
      ? 'Come back tomorrow for a fresh globe.'
      : streak >= 2
        ? `Come back tomorrow to make it a ${streak + 1}-day streak.`
        : 'Come back tomorrow to start a streak.',
  );
</script>

<!-- Frosts the globe once the day's puzzle is done: the globe stays faintly visible behind the glass. -->
<div class="frost" role="region" aria-label="Today's globe is done">
  <div class="card">
    <p class="label">Next globe in</p>
    <p class="clock" aria-hidden="true">{clock}</p>
    <p class="sr-only" aria-live="off">{spoken}</p>
    <p class="come-back">{comeBack}</p>
    {#if onPractice}
      <p class="nudge">Keep your eye sharp with a practice globe while you wait.</p>
      <button class="practice" onclick={onPractice}>Play practice</button>
    {/if}
    <button class="dismiss" onclick={onDismiss}>Look at today's globe</button>
  </div>
</div>

<style>
  /* The globe's canvas reaches up behind the floating header (see Globe.svelte's bleed), so the frost reaches up
     with it: otherwise the band behind the logo and buttons stays sharp. It stays under the header (z-index 5),
     so the buttons sit sharp and tappable on top of the glass, and the card is padded down clear of them. */
  .frost {
    position: absolute;
    top: calc(-1 * var(--header-h, 0px));
    right: 0;
    bottom: 0;
    left: 0;
    z-index: 4;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: calc(var(--header-h, 0px) + 0.75rem) 0.75rem 0.75rem;
    overflow-y: auto;
    background: rgba(8, 6, 22, 0.5);
    -webkit-backdrop-filter: blur(14px) saturate(1.2);
    backdrop-filter: blur(14px) saturate(1.2);
  }
  .card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.35rem;
    text-align: center;
    max-width: 24rem;
    margin: auto;
  }
  p {
    margin: 0;
  }
  .label {
    font-size: 0.8rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    opacity: 0.75;
  }
  .clock {
    font-size: clamp(2.6rem, 11vw, 3.6rem);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    line-height: 1.05;
    color: var(--accent-bright);
  }
  .come-back {
    opacity: 0.9;
  }
  .nudge {
    margin-top: 0.7rem;
    font-size: 0.9rem;
    opacity: 0.7;
  }
  .practice {
    font: inherit;
    margin-top: 0.2rem;
    padding: 0.5rem 1.4rem;
    border-radius: 4px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
  }
  .dismiss {
    font: inherit;
    margin-top: 0.4rem;
    font-size: 0.8rem;
    background: none;
    border: none;
    color: inherit;
    opacity: 0.6;
    text-decoration: underline;
    cursor: pointer;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
</style>
