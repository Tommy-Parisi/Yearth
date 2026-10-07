<script lang="ts">
  let { onClose }: { onClose: () => void } = $props();
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onClose()} />

<div class="overlay" onclick={onClose} role="presentation">
  <div class="modal" onclick={(e) => e.stopPropagation()} onkeydown={(e) => e.stopPropagation()} role="dialog" tabindex="-1" aria-label="How to play">
    <h2>How to play</h2>
    <p class="lead">Every globe is drawn exactly as it was printed on a secret date. Work out the year from its borders.</p>
    <ul>
      <li><strong>Look around.</strong> Drag to spin the globe. Scroll or pinch to zoom.</li>
      <li>
        <strong>See country names.</strong> On a computer, hover over a country. On a phone, tap one and its name
        appears above your finger. (In Blank mode names stay hidden, so you only have the borders.)
      </li>
      <li><strong>Guess the year.</strong> You get six tries. Any year inside the correct window wins.</li>
      <li>
        <strong>After each guess:</strong> the colour shows how near you are: 🟥 far · 🟧 closer · 🟨 close · 🟩 correct. The arrow
        tells you whether the real year is earlier (⬇️) or later (⬆️).
      </li>
      <li><strong>Pick a mode.</strong> Standard shows borders and names. Blank shows borders only, for a harder game.</li>
    </ul>
    <button class="play" onclick={onClose}>Play</button>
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
    padding: 1rem;
    box-sizing: border-box;
  }
  .modal {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1.5rem;
    width: min(26rem, 100%);
    max-height: 100%;
    overflow-y: auto;
    color: var(--text);
    box-sizing: border-box;
  }
  h2 {
    margin: 0 0 0.6rem;
    font-size: 1.15rem;
    text-align: center;
  }
  .lead {
    margin: 0 0 1rem;
    text-align: center;
    font-size: 0.92rem;
    opacity: 0.9;
  }
  ul {
    margin: 0;
    padding-left: 1.1rem;
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    font-size: 0.9rem;
    line-height: 1.45;
  }
  .play {
    margin-top: 1.25rem;
    width: 100%;
    font: inherit;
    font-weight: 600;
    padding: 0.6rem;
    border-radius: 999px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
  }
  .play:hover {
    background: #4747f0;
    border-color: #4747f0;
  }
</style>
