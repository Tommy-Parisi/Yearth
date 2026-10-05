<script lang="ts">
  import Game from './routes/Game.svelte';
  import StatsModal from './lib/stats/StatsModal.svelte';
  import ConsentBanner from './lib/ads/ConsentBanner.svelte';
  import { reopenConsent } from './lib/ads/consent';
  import { onMount } from 'svelte';
  import FeedbackModal from './lib/feedback/FeedbackModal.svelte';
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

<main>
  <header>
    <h1>Yearth <span class="demo">demo</span></h1>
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
    <button class="linklike" onclick={reopenConsent}>Ad choices</button>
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
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
    padding: 0.6rem 1rem;
    border-bottom: 1px solid #2a241c;
  }
  h1 {
    margin: 0;
    font-size: 1.2rem;
    letter-spacing: 0.08em;
  }
  .demo {
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    border: 1px solid #5b5143;
    border-radius: 3px;
    padding: 0.1rem 0.35rem;
    vertical-align: middle;
    opacity: 0.8;
  }
  nav {
    display: flex;
    gap: 0.4rem;
    flex-wrap: wrap;
  }
  nav button {
    font: inherit;
    font-size: 0.85rem;
    padding: 0.3rem 0.7rem;
    border-radius: 4px;
    border: 1px solid #5b5143;
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  nav button.active {
    background: #e8dcc0;
    color: #1a1410;
    border-color: #e8dcc0;
  }
  .game-host {
    flex: 1;
    min-height: 0;
  }
  footer {
    display: flex;
    justify-content: center;
    gap: 1.25rem;
    padding: 0.35rem 1rem;
    border-top: 1px solid #2a241c;
    font-size: 0.72rem;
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
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 1rem;
    background: #17120d;
    border-bottom: 1px solid #2a241c;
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
    border: 1px solid #e8dcc0;
    background: #e8dcc0;
    color: #1a1410;
    cursor: pointer;
  }
</style>
