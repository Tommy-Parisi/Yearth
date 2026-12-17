<script lang="ts">
  import Game from './routes/Game.svelte';
  import StatsModal from './lib/stats/StatsModal.svelte';
  import { onMount } from 'svelte';
  import FeedbackModal from './lib/feedback/FeedbackModal.svelte';
  import HelpModal from './lib/HelpModal.svelte';
  import Logo from './lib/Logo.svelte';
  import type { ReportContext } from './lib/feedback/report';
  import { practicePool, randomPracticePuzzleNumber, todaysPuzzleNumber } from './lib/game/puzzle';
  import { gameStatusAfter } from './lib/game/logic';
  import { reportPractice } from './lib/stats/events';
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
  // true while any round (daily or practice) is under way: the menu is tucked away so nothing pulls the player out of it
  let inRound = $state(false);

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
    // pickPractice also runs at page load to pre-pick a globe, so the count is taken here, where a round really begins
    const saved = loadTodayProgress(todaysPuzzleNumber());
    reportPractice('practice_start', saved && gameStatusAfter(saved.guesses) !== 'playing' ? 'after-daily' : 'daily-unplayed');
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
    {#if !inRound}
      <nav>
        <button class:active={mode === 'daily'} onclick={startDaily}>Daily #{dailyNumber}</button>
        <button class:active={mode === 'practice'} onclick={startPractice}>Practice</button>
        <button onclick={() => (showStats = true)}>Stats</button>
        <button onclick={() => (feedback = { kind: 'feedback', mode })}>Feedback</button>
        <button onclick={() => (showHelp = true)} aria-label="How to play">?</button>
      </nav>
    {:else}
      <!-- the rest of the menu is tucked away mid-round, but the how-to-play button stays, in the top corner -->
      <button class="help-corner" onclick={() => (showHelp = true)} aria-label="How to play">?</button>
    {/if}
  </header>

  {#if showHelp}
    <HelpModal onClose={dismissHelp} />
  {/if}

  <div class="game-host">
    {#key `${mode}:${puzzleNumber}:${nonce}`}
      <Game
        {puzzleNumber}
        practice={mode === 'practice'}
        onNext={startPractice}
        {practiceBlank}
        onModeChosen={(blank) => (practiceBlank = blank)}
        onRoundChange={(r) => (inRound = r)}
        onReportGlobe={(ctx) => (feedback = ctx)}
      />
    {/key}
  </div>

  <footer>
    <a href="./about.html" target="_blank" rel="noopener">About &amp; credits</a>
    <a href="./privacy.html" target="_blank" rel="noopener">Privacy</a>
    <!-- Real, readable text about the game that stays in the page (search engines read the rendered page, and the
         game replaces the static text in index.html). Styled like the links beside it and closed until opened. -->
    <details class="what">
      <summary>What is Yearth?</summary>
      <div class="what-panel">
        <p>
          Yearth is a daily game of borders, names and history. Each puzzle is a globe drawn as it would have been printed on a secret date.
          Spin it, zoom in, read the country names and spot the tells, then name the year in six guesses. Any year inside the correct window wins.
        </p>
        <p>
          The borders come from OpenHistoricalMap (CC0) and Wikidata. See <a href="./methodology.html" target="_blank" rel="noopener">how the globes are made</a>
          or <a href="./about.html" target="_blank" rel="noopener">the credits</a>.
        </p>
      </div>
    </details>
  </footer>

  {#if showStats}
    <StatsModal onClose={() => (showStats = false)} />
  {/if}

  {#if feedback}
    <FeedbackModal context={feedback} onClose={() => (feedback = null)} />
  {/if}

</main>

<style>
  :global(html, body) {
    margin: 0;
    height: 100%;
    overscroll-behavior: none; /* no rubber-band bounce on phones */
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
  /* A centered masthead, floating on the page with no bar behind it: the wordmark on top, the navigation as a row of pills beneath it. */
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
  .help-corner {
    position: absolute;
    top: 0.7rem;
    right: 0.75rem;
    pointer-events: auto;
    width: 2rem;
    height: 2rem;
    padding: 0;
    display: grid;
    place-items: center;
    font: inherit;
    font-size: 0.85rem;
    border-radius: 50%;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }
  .help-corner:hover {
    background: #4747f0;
    border-color: #4747f0;
  }
  .help-corner:focus-visible {
    outline: 2px solid var(--accent-bright);
    outline-offset: 2px;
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
  /* like the header, the footer floats over the page with nothing behind it: the game fills the whole height and
     the links sit on top at the bottom edge (the game keeps its own bottom padding clear of them). */
  footer {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 5;
    pointer-events: none;
    display: flex;
    justify-content: center;
    gap: 1.25rem;
    padding: 0.9rem 1rem 0.25rem;
    font-size: 0.68rem;
    line-height: 1.3;
    /* translucent: fades whatever scrolls beneath into the page color so the links stay readable */
    background: linear-gradient(to top, rgba(8, 6, 22, 0.88) 35%, rgba(8, 6, 22, 0));
  }
  footer a {
    pointer-events: auto;
  }
  footer a {
    color: inherit;
    opacity: 0.55;
    text-decoration: underline;
  }
  footer a:hover {
    opacity: 0.9;
  }
  /* not positioned itself: the panel is placed against the footer, so it stays centred on the page */
  .what {
    pointer-events: auto;
  }
  .what summary {
    list-style: none;
    cursor: pointer;
    opacity: 0.55;
    text-decoration: underline;
  }
  .what summary::-webkit-details-marker {
    display: none;
  }
  .what summary:hover,
  .what[open] summary {
    opacity: 0.9;
  }
  /* opens upward over the page, so the footer never grows */
  .what-panel {
    position: absolute;
    bottom: calc(100% + 0.6rem);
    left: 50%;
    transform: translateX(-50%);
    width: min(26rem, 92vw);
    padding: 0.8rem 1rem;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: rgba(8, 6, 22, 0.97); /* near solid, so the game behind it doesn't show through the text */
    color: var(--text-dim);
    font-size: 0.8rem;
    line-height: 1.45;
    text-align: left;
  }
  .what-panel p {
    margin: 0 0 0.5rem;
  }
  .what-panel p:last-child {
    margin: 0;
  }
  .what-panel a {
    opacity: 0.9;
  }
</style>
