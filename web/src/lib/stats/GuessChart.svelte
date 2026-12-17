<script lang="ts">
  import type { GlobalStats } from './global';

  // How everyone's finished games ended: solved on guess 1..6, or not solved. The player's own result is lit up.
  let { stats, mine }: { stats: GlobalStats; mine: number | 'loss' } = $props();

  const counts = $derived([...stats.distribution, stats.losses]);
  const finished = $derived(counts.reduce((a, b) => a + b, 0));
  const tallest = $derived(Math.max(...counts, 1));
  const labels = ['1', '2', '3', '4', '5', '6', '✗'];
  const mineIndex = $derived(mine === 'loss' ? 6 : mine - 1);
  const description = $derived(
    counts.map((n, i) => `${i === 6 ? 'not solved' : `solved in ${labels[i]}`}: ${finished ? Math.round((n / finished) * 100) : 0}%`).join(', '),
  );
</script>

<div class="chart" role="img" aria-label={`How other players did. ${description}.`}>
  {#each counts as n, i (i)}
    <div class="col" class:mine={i === mineIndex}>
      <span class="pct">{finished ? Math.round((n / finished) * 100) : 0}%</span>
      <span class="bar" style="height: {Math.max(0.25, (n / tallest) * 5)}rem"></span>
      <span class="label">{labels[i]}</span>
    </div>
  {/each}
</div>
<p class="caption">Guesses it took everyone</p>

<style>
  .chart {
    display: flex;
    align-items: flex-end;
    gap: 0.45rem;
    width: min(20rem, 92%);
    height: 7.5rem;
    margin-top: 0.2rem;
  }
  .col {
    flex: 1;
    min-width: 0;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end; /* the percentage sits right on top of its bar, whatever the bar's height */
    gap: 0.2rem;
  }
  .bar {
    display: block;
    width: 100%;
    min-height: 0;
    border-radius: 4px 4px 0 0;
    background: var(--line);
  }
  .mine .bar {
    background: var(--accent-bright);
  }
  .pct,
  .label {
    font-size: 0.78rem;
    color: var(--text-dim);
    line-height: 1;
  }
  .mine .pct,
  .mine .label {
    color: var(--text);
    font-weight: 700;
  }
  .caption {
    margin: 0;
    font-size: 0.78rem;
    color: var(--text-dim);
  }
</style>
