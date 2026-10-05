<script lang="ts">
  import Game from './routes/Game.svelte';
  import StatsModal from './lib/stats/StatsModal.svelte';
  import ConsentBanner from './lib/ads/ConsentBanner.svelte';
  import { adsAreOn, reopenConsent } from './lib/ads/consent';
  import { onMount } from 'svelte';
  import FeedbackModal from './lib/feedback/FeedbackModal.svelte';
  import Logo from './lib/Logo.svelte';
  import type { ReportContext } from './lib/feedback/report';
  import { practicePool, randomPracticePuzzleNumber, todaysPuzzleNumber } from './lib/game/puzzle';
  import { gameStatusAfter } from './lib/game/logic';
  import { loadPracticeSeen, loadTodayProgress, markPracticeSeen } from './lib/stats/local';

  type Mode = 'daily' | 'practice';

  let mode = $state<Mode>('daily');
  let practiceNumber = $state(pickPractice());
  // Standard / no-labels pick for practice, kept for the whole page session
  let practiceBlank = $state<boolean | null>(null);
  let nonce = $state(0); // bumps to force a fresh Game even if the puzzle number repeats
  let showStats = $state(false);
  let feedback = $state<ReportContext | null>(null);
  let showHelp = $state(helpUnseen());
  let headerH = $state(0);

  // The daily puzzle rolls over at midnight US Eastern (see todaysPuzzleNumber). A page left open (or a tab woken from sleep)
  // past midnight must move to the new day instead of showing yesterday's puzzle.
  let dailyNumber = $state(todaysPuzzleNumber());
  function checkRollover() {
    const today = todaysPuzzleNumber();
    if (today !== dailyNumber) {
      dailyNumber = today;
      if (mode === 'daily') nonce++; // reload the game for the new day (yesterday's result stays saved)
    }
  }
  onMount(() => {
    const timer = setInterval(checkRollover, 60_000);
    document.addEventListener('visibilitychange', checkRollover);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', checkRollover);
    };
  });
  const puzzleNumber = $derived(mode === 'daily' ? dailyNumber : practiceNumber);

  function helpUnseen(): boolean {
    try {
      return localStorage.getItem('yearth:seen-help') === null;
    } catch {
      return true;
    }
  }

  function dismissHelp() {
    showHelp = false;
    try {
      localStorage.setItem('yearth:seen-help', '1');
    } catch {
      // best-effort
    }
  }

  /** Practice offers the practice-only set, every finished day, and today's daily if the player has
   * already completed it; it prefers puzzles they haven't practised yet. */
  function pickPractice(exclude?: number): number {
    const saved = loadTodayProgress(todaysPuzzleNumber());
    const includeToday = !!saved && gameStatusAfter(saved.guesses) !== 'playing';
    const n = randomPracticePuzzleNumber({ exclude, includeToday, seen: loadPracticeSeen() });
    markPracticeSeen(n, practicePool({ includeToday }));
    return n;
  }

  function startPractice() {
    practiceNumber = pickPractice(practiceNumber);
    mode = 'practice';
    nonce++;
  }

  function startDaily() {
    mode = 'daily';
    nonce++;
  }
</script>

<main style="--header-h: {headerH}px">
  <header bind:clientHeight={headerH}>
    <Logo />
    <nav>
      <button class:active={mode === 'daily'} onclick={startDaily}>Daily #{dailyNumber}</button>
      <button class:active={mode === 'practice'} onclick={startPractice}>Practice</button>
      <button onclick={() => (showStats = true)}>Stats</button>
      <button onclick={() => (feedback = { kind: 'feedback', mode })}>Feedback</button>
      <button onclick={() => (showHelp = true)} aria-label="How to play">?</button>
    </nav>
  </header>

  {#if showHelp}
    <div class="help" role="note">
      <p>
        This globe is drawn as it was printed on a secret date. Spin it (drag), zoom (scroll), and guess the
        year in six tries. Any year inside the correct window wins. 🟩 hit · 🟨 within 5 · 🟧 within 15 · 🟥 farther.
        Blank mode hides country names.
      </p>
      <button onclick={dismissHelp}>Got it</button>
    </div>
  {/if}

  <div class="game-host">
    {#key `${mode}:${puzzleNumber}:${nonce}`}
      <Game
        {puzzleNumber}
        practice={mode === 'practice'}
        onNext={startPractice}
        {practiceBlank}
        onModeChosen={(blank) => (practiceBlank = blank)}
        onReportGlobe={(ctx) => (feedback = ctx)}
      />
    {/key}
  </div>

  <footer>
    <a href="./about.html" target="_blank" rel="noopener">About &amp; credits</a>
    <a href="./privacy.html" target="_blank" rel="noopener">Privacy</a>
    {#if adsAreOn()}<button class="linklike" onclick={reopenConsent}>Ad choices</button>{/if}
  </footer>

  {#if showStats}
    <StatsModal onClose={() => (showStats = false)} />
  {/if}

  {#if feedback}
    <FeedbackModal context={feedback} onClose={() => (feedback = null)} />
  {/if}

  <ConsentBanner />
</main>

<style>
  :global(html, body) {
    margin: 0;
    height: 100%;
    background: var(--bg);
    color: var(--text);
    font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
  }
  :global(#app) {
    height: 100%;
  }
  main {
    display: flex;
    flex-direction: column;
    height: 100%;
    position: relative;
  }
  /* A centred masthead, floating on the page with no bar behind it: the wordmark on top, the navigation as a row of pills beneath it. */
  /* The header floats over the top of the page; the globe is drawn behind it (see Globe.svelte's bleed) so a
     zoomed-in globe runs up behind the wordmark and buttons instead of being cut off under them. */
  header {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    z-index: 5;
    pointer-events: none;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.7rem;
    padding: 0.95rem 1rem 0.4rem;
  }
  nav {
    display: flex;
    justify-content: center;
    gap: 0.45rem;
    flex-wrap: wrap;
  }
  header :global(.logo),
  nav {
    pointer-events: auto;
  }
  nav button {
    font: inherit;
    font-size: 0.74rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    padding: 0.38rem 0.95rem;
    border-radius: 999px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
    transition: color 0.15s, border-color 0.15s, background 0.15s;
  }
  nav button:hover {
    background: #4747f0;
    border-color: #4747f0;
  }
  /* every pill is filled so it reads over the globe; the selected one flips to a light fill with dark text */
  nav button.active {
    background: var(--text);
    color: var(--bg);
    border-color: var(--text);
  }
  nav button:focus-visible {
    outline: 2px solid var(--accent-bright);
    outline-offset: 2px;
  }
  .game-host {
    flex: 1;
    min-height: 0;
  }
  footer {
    display: flex;
    justify-content: center;
    gap: 1.25rem;
    padding: 0.2rem 1rem;
    font-size: 0.68rem;
    line-height: 1.3;
  }
  footer a,
  .linklike {
    color: inherit;
    opacity: 0.55;
    text-decoration: underline;
    font: inherit;
    background: none;
    border: none;
    padding: 0;
    cursor: pointer;
  }
  footer a:hover,
  .linklike:hover {
    opacity: 0.9;
  }
  .help {
    order: 0;
    margin-top: var(--header-h);
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 1rem;
    font-size: 0.8rem;
  }
  .help p {
    margin: 0;
    flex: 1;
    opacity: 0.85;
  }
  .help button {
    font: inherit;
    padding: 0.3rem 0.8rem;
    border-radius: 4px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
  }
</style>
