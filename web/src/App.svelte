<script lang="ts">
  import Globe from './lib/globe/Globe.svelte';
</script>

<main>
  <header>
    <h1>Yearth — M0 spike (hover labels)</h1>
    <p>
      Drag to spin, scroll/pinch to zoom, hover a country to see its name.
      Borders shown are present-day (Natural Earth via
      <code>world-atlas</code>) as a placeholder — the dated-snapshot
      pipeline comes in M1&ndash;M2.
    </p>
  </header>
  <div class="stage">
    <Globe topoUrl="/globes/placeholder-present-day.topo.json" />
  </div>
</main>

<style>
  :global(html, body) {
    margin: 0;
    height: 100%;
    background: #05070d;
    color: #e8dcc0;
    font-family: system-ui, sans-serif;
  }
  :global(#app) {
    height: 100%;
  }
  main {
    display: flex;
    flex-direction: column;
    height: 100%;
  }
  header {
    padding: 1rem 1.5rem;
    text-align: center;
  }
  h1 {
    margin: 0 0 0.5rem;
    font-size: 1.25rem;
    letter-spacing: 0.05em;
  }
  p {
    margin: 0;
    max-width: 40rem;
    margin-inline: auto;
    opacity: 0.75;
    font-size: 0.9rem;
  }
  .stage {
    flex: 1;
    min-height: 0;
  }
</style>
