<script lang="ts">
  import { loadStats } from './local';

  let { onClose }: { onClose: () => void } = $props();

  const stats = loadStats();
  const winPct = stats.played > 0 ? Math.round((stats.wins / stats.played) * 100) : 0;
  const maxCount = Math.max(1, ...stats.distribution);
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onClose()} />

<div class="overlay" onclick={onClose} role="presentation">
  <div class="modal" onclick={(e) => e.stopPropagation()} onkeydown={(e) => e.stopPropagation()} role="dialog" tabindex="-1" aria-label="Your stats">
    <h2>Your stats</h2>
    <div class="summary">
      <div><strong>{stats.played}</strong><span>Played</span></div>
      <div><strong>{winPct}</strong><span>Win %</span></div>
      <div><strong>{stats.currentStreak}</strong><span>Streak</span></div>
      <div><strong>{stats.maxStreak}</strong><span>Max streak</span></div>
    </div>
    <h3>Guess distribution</h3>
    <div class="distribution">
      {#each stats.distribution as count, i (i)}
        <div class="bar-row">
          <span class="bar-label">{i + 1}</span>
          <div class="bar-track">
            <div class="bar" style="width: {(count / maxCount) * 100}%">
              {#if count > 0}<span class="bar-count">{count}</span>{/if}
            </div>
          </div>
        </div>
      {/each}
    </div>
    <button class="close" onclick={onClose}>Close</button>
  </div>
</div>

<style>
  .overlay {
    position: fixed;
    inset: 0;
    background: var(--veil);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 200;
  }
  .modal {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1.5rem;
    width: min(22rem, 90vw);
    color: var(--text);
  }
  h2 {
    margin: 0 0 1rem;
    font-size: 1.1rem;
    text-align: center;
  }
  h3 {
    margin: 1rem 0 0.5rem;
    font-size: 0.85rem;
    opacity: 0.75;
  }
  .summary {
    display: flex;
    justify-content: space-around;
    text-align: center;
  }
  .summary div {
    display: flex;
    flex-direction: column;
  }
  .summary strong {
    font-size: 1.4rem;
  }
  .summary span {
    font-size: 0.7rem;
    opacity: 0.65;
  }
  .distribution {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }
  .bar-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.8rem;
  }
  .bar-label {
    width: 1ch;
    opacity: 0.7;
  }
  .bar-track {
    flex: 1;
  }
  .bar {
    background: var(--text-dim);
    min-width: 1.5rem;
    text-align: right;
    padding: 0.1rem 0.4rem;
    border-radius: 2px;
    color: var(--bg);
    font-weight: 600;
  }
  .bar-count {
    font-size: 0.75rem;
  }
  .close {
    margin-top: 1.25rem;
    width: 100%;
    font: inherit;
    padding: 0.5rem;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }
</style>
