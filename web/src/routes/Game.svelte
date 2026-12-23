<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import Globe from '../lib/globe/Globe.svelte';
  import Confetti from '../lib/game/Confetti.svelte';
  import AdSlot from '../lib/ads/AdSlot.svelte';
  import { evaluateGuess, gameStatusAfter, MAX_GUESSES, MIN_YEAR, validYearRange } from '../lib/game/logic';
  import { shareBody, shareMessage, SITE_URL, BAND_BLOCK, DIRECTION_ARROW, HIT_MARK, MIN_SHARED_STREAK } from '../lib/game/share';
  import NextGlobe from '../lib/game/NextGlobe.svelte';
  import type { ReportContext } from '../lib/feedback/report';
  import { loadPuzzle } from '../lib/game/puzzle';
  import type { Guess, Puzzle } from '../lib/game/types';
  import { loadStats, loadTodayProgress, recordResult, saveTodayProgress } from '../lib/stats/local';
  import { reportFinish, reportOnce, reportPractice, reportStart } from '../lib/stats/events';
  import GuessChart from '../lib/stats/GuessChart.svelte';
  import { fetchGlobalStats, percentileFasterThan, type GlobalStats } from '../lib/stats/global';

  let {
    puzzleNumber,
    practice = false,
    onNext,
    onReportGlobe,
    practiceBlank = null,
    onModeChosen,
    onRoundChange,
  }: {
    puzzleNumber: number;
    practice?: boolean;
    onNext?: () => void;
    onReportGlobe?: (ctx: ReportContext) => void;
    /** practice only: the mode picked earlier this session, so it isn't asked again every globe */
    practiceBlank?: boolean | null;
    onModeChosen?: (blank: boolean) => void;
    /** true from the moment a mode is picked until the round ends, so the page can tuck its menu away */
    onRoundChange?: (inRound: boolean) => void;
  } = $props();

  // with only a handful of finishers a percentage means nothing, so the comparison waits for a few more
  const MIN_PLAYERS_TO_COMPARE = 10;

  const currentYear = new Date().getFullYear();

  let puzzle = $state<Puzzle | null>(null);
  let loadError = $state<string | null>(null);
  let blankMode = $state<boolean | null>(null); // null = not yet chosen
  let guesses = $state<Guess[]>([]);
  let guessInput = $state(Math.round((MIN_YEAR + currentYear) / 2));
  let resultRecorded = $state(false);
  // when this page saw the first guess; stays null for a game reloaded half way, so no time is reported for it
  let roundStartedAt: number | null = null;
  let globalStats = $state<GlobalStats | null>(null);
  let copied = $state(false);
  let shareFallback = $state<string | null>(null);
  let dockH = $state(0); // height of the floating bottom panel, so the globe centers itself above it
  let globe = $state<{ spin: () => void; refit: () => void } | null>(null);
  let confettiShots = $state(0);
  // the daily streak as of this result, for the results line and the shared text
  let streak = $state(0);
  // the "next globe" frost over the globe once the daily is done; it waits for the win to be enjoyed first
  let showNext = $state(false);
  let nextTimer: ReturnType<typeof setTimeout> | undefined;
  // true once a guess has been made on this page, as opposed to a finished game reloaded from saved progress
  let guessedHere = false;

  const status = $derived(gameStatusAfter(guesses));
  const gameOver = $derived(status !== 'playing');

  // the globe centers itself in the space between the header and the bottom panel, so tell it when that changes
  $effect(() => {
    void dockH;
    void gameOver;
    void blankMode;
    globe?.refit();
  });

  $effect(() => {
    onRoundChange?.(blankMode !== null && !gameOver);
    return () => onRoundChange?.(false);
  });

  $effect(() => {
    // re-run whenever puzzleNumber changes (practice picks a new one)
    const n = puzzleNumber;
    puzzle = null;
    loadError = null;
    // untracked: picking a mode updates practiceBlank, which must not restart this game
    blankMode = practice ? untrack(() => practiceBlank) : null;
    guesses = [];
    resultRecorded = false;
    streak = 0;
    showNext = false;
    clearTimeout(nextTimer);
    guessedHere = false;
    roundStartedAt = null;
    globalStats = null;
    copied = false;
    shareFallback = null;

    loadPuzzle(n)
      .then((p) => {
        puzzle = p;
        if (!practice) {
          const saved = loadTodayProgress(n, p.key);
          if (saved) {
            guesses = saved.guesses;
            blankMode = saved.blankMode;
          }
        }
      })
      .catch((e) => {
        loadError = e instanceof Error ? e.message : String(e);
      });
  });

  $effect(() => {
    if (gameOver && !resultRecorded) {
      resultRecorded = true;
      if (!practice) {
        const gamesBefore = loadStats().played;
        streak = recordResult(puzzleNumber, status === 'won', guesses.length).currentStreak;
        // a game finished just now holds the frost back long enough to enjoy the win (the globe spins, confetti falls)
        nextTimer = setTimeout(() => (showNext = true), guessedHere ? 2200 : 0);
        reportFinish(puzzleNumber, {
          guesses,
          won: status === 'won',
          gamesBefore,
          blank: blankMode ?? false,
          elapsedMs: roundStartedAt === null ? null : Date.now() - roundStartedAt,
        });
      } else {
        reportPractice('practice_finish', status === 'won' ? 'win' : 'loss');
      }
      fetchGlobalStats(puzzleNumber).then((s) => (globalStats = s));
    }
  });

  // Side ads only on wide (desktop) screens; mounted conditionally so a narrow
  // screen never loads them at all.
  let wide = $state(false);
  onMount(() => {
    const query = window.matchMedia('(min-width: 1100px)');
    wide = query.matches;
    const update = (e: MediaQueryListEvent) => (wide = e.matches);
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  });

  function chooseMode(blank: boolean) {
    blankMode = blank;
    if (practice) onModeChosen?.(blank);
  }

  // The number box can be empty or out of range (typed, pasted); never let that burn a guess.
  const validGuess = $derived(
    Number.isInteger(guessInput) && guessInput >= MIN_YEAR && guessInput <= currentYear,
  );

  // On a phone, the first tap on Guess while the keyboard is up can be spent closing the keyboard (the page
  // shifts under the finger and the click never lands). So a touch submits on the touch itself, and the click
  // that follows it is ignored. A mouse or keyboard (Enter/Space) still goes through the normal click.
  let lastTouchSubmit = 0;
  function tapGuess(e: PointerEvent) {
    if (e.pointerType !== 'touch') return;
    e.preventDefault();
    lastTouchSubmit = performance.now();
    submitGuess();
  }
  function clickGuess() {
    if (performance.now() - lastTouchSubmit < 700) return;
    submitGuess();
  }

  function submitGuess() {
    if (!puzzle || gameOver || blankMode === null || !validGuess) return;
    const guess = evaluateGuess(guessInput, puzzle.window, currentYear);
    guessedHere = true;
    if (guesses.length === 0) {
      roundStartedAt = Date.now();
      if (!practice) reportStart(puzzleNumber);
    }
    guesses = [...guesses, guess];
    if (guess.band === 'hit') {
      // celebrate only a win made right now, never one reloaded from saved progress
      confettiShots += 1;
      globe?.spin();
    }
    if (!practice) {
      saveTodayProgress({ puzzleNumber, puzzleKey: puzzle.key, guesses, blankMode });
    }
  }

  // Last resort for pages not served over HTTPS (the async clipboard API is unavailable there): a hidden textarea
  // and the old copy command.
  function legacyCopy(text: string): boolean {
    const box = document.createElement('textarea');
    box.value = text;
    box.setAttribute('readonly', '');
    box.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
    document.body.appendChild(box);
    box.select();
    box.setSelectionRange(0, text.length);
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } catch {
      ok = false;
    }
    box.remove();
    return ok;
  }

  function markCopied() {
    if (!practice) reportOnce('share', puzzleNumber, 'copied');
    copied = true;
    shareFallback = null;
    setTimeout(() => (copied = false), 2000);
  }

  async function copyShare() {
    if (!puzzle) return;
    const options = { streak, practice };
    const text = shareMessage(puzzle.n, guesses, blankMode ?? false, options);
    // On a phone the native share sheet is the natural thing (and works without clipboard permission)
    if (typeof navigator.share === 'function' && window.matchMedia('(pointer: coarse)').matches) {
      try {
        // the link goes in its own field: iOS drops a bare link from the text, but attaches `url` properly
        await navigator.share({ text: shareBody(puzzle.n, guesses, blankMode ?? false, options), url: SITE_URL });
        if (!practice) reportOnce('share', puzzleNumber, 'native');
        return;
      } catch (e) {
        if (e instanceof DOMException && e.name === 'AbortError') return; // they closed the sheet
        // anything else: fall through to copying
      }
    }
    try {
      await navigator.clipboard.writeText(text);
      markCopied();
      return;
    } catch {
      // unavailable or refused: try the older way
    }
    if (legacyCopy(text)) {
      markCopied();
      return;
    }
    // nothing worked: show the text so it can be copied by hand
    if (!practice) reportOnce('share', puzzleNumber, 'fallback');
    shareFallback = text;
  }

  const bandTitle: Record<Guess['band'], string> = {
    hit: 'Inside the window',
    hot: 'Close',
    warm: 'Getting closer',
    cold: 'Far',
  };

  const liveMessage = $derived.by(() => {
    const g = guesses[guesses.length - 1];
    if (!g) return '';
    const n = guesses.length;
    if (g.band === 'hit') return `Guess ${n}: ${g.year}. Correct!`;
    const away = { hot: 'close', warm: 'getting closer', cold: 'far' }[g.band];
    return `Guess ${n}: ${g.year}. ${away}; the answer is ${g.direction}.`;
  });

  function reportGlobe() {
    if (!puzzle) return;
    reportOnce('report', puzzleNumber, 'clicked');
    onReportGlobe?.({
      kind: 'globe',
      puzzleNumber,
      renderDate: puzzle.render_date,
      window: puzzle.window,
      tells: puzzle.tells,
      mode: practice ? 'practice' : 'daily',
    });
  }
</script>

<Confetti fire={confettiShots} />

<!-- announced by screen readers after each guess; the visible slots are not enough on their own -->
<p class="sr-only" aria-live="polite">{liveMessage}</p>

{#if loadError}
  <p class="error">Couldn't load this puzzle: {loadError}</p>
{:else if !puzzle}
  <p class="loading">Loading puzzle…</p>
{:else}
  <div class="game" class:choosing={blankMode === null} class:floating={!gameOver} style="--dock-h: {gameOver ? 0 : dockH}px">
    <div class="stage-row">
      {#if wide}<AdSlot slot="side-left" variant="side" />{/if}
      <div class="stage">
        <Globe bind:this={globe} topoUrl={puzzle.globe} dashedUrl={puzzle.undefined_borders} showNames={blankMode !== true && !(gameOver && showNext)} pageScrolls={gameOver} />
        {#if !practice && gameOver && showNext}
          <NextGlobe won={status === 'won'} {streak} onPractice={onNext} onDismiss={() => (showNext = false)} />
        {/if}
      </div>
      {#if wide}<AdSlot slot="side-right" variant="side" />{/if}
    </div>

    <!-- While a round is on, this floats over the bottom of the globe (like the header over the top); once the round
         is over it drops back into the page so the results can be read and scrolled. -->
    <div class="bottom" class:dock={!gameOver} bind:clientHeight={dockH}>
      {#if blankMode === null}
        <div class="mode-choice">
          <p>How do you want to play?</p>
          <div class="mode-buttons">
            <button onclick={() => chooseMode(false)}>Standard ★<span>borders + names</span></button>
            <button onclick={() => chooseMode(true)}>Blank<span>borders only</span></button>
          </div>
        </div>
      {/if}

      {#if blankMode !== null}
        <div class="guess-area">
          {#if !gameOver}
            <div class="guess-input">
              <input type="range" min={MIN_YEAR} max={currentYear} bind:value={guessInput} aria-label="Year guess slider" />
              <input
                type="number"
                min={MIN_YEAR}
                max={currentYear}
                bind:value={guessInput}
                aria-label="Year guess"
                inputmode="numeric"
                enterkeyhint="go"
                onkeydown={(e) => e.key === 'Enter' && submitGuess()}
              />
              <button class="submit" onpointerdown={tapGuess} onclick={clickGuess} disabled={!validGuess}>Guess ({MAX_GUESSES - guesses.length} left)</button>
            </div>
          {:else}
            {@const [first, last] = validYearRange(puzzle.window, currentYear)}
            <div class="reveal">
              <p class="result">{status === 'won' ? 'Solved!' : 'Out of guesses'}</p>
              {#if !practice && status === 'won' && streak >= MIN_SHARED_STREAK}
                <p class="streak">🔥 {streak}-day streak</p>
              {/if}
              <p class="window">
                {#if first === last}Correct: {first}{:else}Correct: any year {first}&ndash;{last}{/if}
              </p>
              <ul class="tells">
                {#each puzzle.tells as tell (tell.date)}
                  <li>
                    <a href={`https://www.openhistoricalmap.org/${tell.entity.replace('ohm:', 'relation/')}`} target="_blank" rel="noopener">
                      {tell.date}: {tell.text}
                    </a>
                  </li>
                {/each}
              </ul>

              {#if globalStats && globalStats.totalPlayers >= MIN_PLAYERS_TO_COMPARE}
                {@const pct = status === 'won' ? percentileFasterThan(globalStats, guesses.length) : null}
                {#if pct !== null}
                  <p class="global-stats">You beat <strong>{pct}%</strong> of players</p>
                {/if}
                <GuessChart stats={globalStats} mine={status === 'won' ? guesses.length : 'loss'} />
              {/if}

              <div class="reveal-actions">
                <button class="share share-main" onclick={copyShare}>{copied ? 'Copied!' : 'Share result'}</button>
                {#if !practice}
                  <p class="share-hint">Everyone gets the same globe today. Send it to a friend.</p>
                {:else if onNext}
                  <button class="share secondary" onclick={onNext}>Next globe</button>
                {/if}
              </div>
              {#if shareFallback}
                <textarea class="share-fallback" readonly rows="8" onfocus={(e) => e.currentTarget.select()} aria-label="Your result, ready to copy">{shareFallback}</textarea>
              {/if}
              {#if onReportGlobe}
                <button class="report" onclick={reportGlobe}>Is this globe wrong?</button>
              {/if}
            </div>
          {/if}

          <!-- Six fixed slots, filled left to right, so the window is the same height from
               the first guess to the last. Keyed by position: the same year can be guessed
               twice, and duplicate keys would break rendering. -->
          <div class="guess-slots">
            {#each { length: MAX_GUESSES } as _, i (i)}
              {@const g = guesses[i]}
              <div class="slot" class:filled={!!g}>
                {#if g}
                  <span class="slot-year">{g.year}</span>
                  <span class="slot-marks">
                    <span title={bandTitle[g.band]}>{BAND_BLOCK[g.band]}</span><span
                      title={g.direction ? `The answer is ${g.direction}` : 'Correct'}>{g.direction ? DIRECTION_ARROW[g.direction] : HIT_MARK}</span
                    >
                  </span>
                {:else}
                  <span class="slot-n">{i + 1}</span>
                {/if}
              </div>
            {/each}
          </div>
          <p class="legend">🟥 far · 🟧 closer · 🟨 close · 🟩 correct &nbsp;|&nbsp; ⬆️ answer is later · ⬇️ earlier</p>
        </div>

        {#if gameOver}
          <AdSlot slot="below-guess-bar" />
          <AdSlot slot="reveal-screen" />
        {/if}
      {/if}
    </div>
  </div>
{/if}

<style>
  .game {
    position: relative;
    display: flex;
    flex-direction: column;
    height: 100%;
    overflow-y: auto;
    /* keep the guess bar well clear of the bottom edge, where the OS dock pops up */
    padding-bottom: 5rem;
    /* the header floats above the page; the globe's canvas starts behind it */
    padding-top: var(--header-h, 0px);
    box-sizing: border-box;
  }
  /* While a round is on, the globe fills the page and the bottom panel floats over its lower part; the panel keeps
     a soft fade of the page color behind it so the controls stay readable. */
  .game.floating {
    padding-bottom: 0;
    /* everything fits on screen during a round, so nothing here should scroll (on a phone it only rubber-bands) */
    overflow: hidden;
    overscroll-behavior: none;
  }
  .game.floating .stage-row {
    flex: 1 1 0;
    min-height: 0;
  }
  /* After the round the results sit under the globe, so the globe gets a fixed, smaller height (otherwise it keeps
     the full-page size it had under the floating panel and pushes the results off the bottom of the screen). */
  .game:not(.floating) .stage-row {
    flex: 0 0 auto;
    height: clamp(260px, 42vh, 480px);
    min-height: 0;
  }
  .dock {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 3;
    /* just clears the footer links that float at the very bottom edge (the guess area has its own bottom padding) */
    padding-bottom: 0.5rem;
    background: linear-gradient(to top, rgba(8, 6, 22, 0.9) 60%, rgba(8, 6, 22, 0));
    padding-top: 1.2rem;
    /* the panel's own area stays click-through so the globe can still be dragged behind it */
    pointer-events: none;
  }
  .dock :global(button),
  .dock :global(input) {
    pointer-events: auto;
  }
  /* a finger on the slider, year box or Guess button must not scroll or bounce the page vertically; the slider
     keeps its sideways drag */
  .dock :global(button),
  .dock :global(input[type='number']) {
    touch-action: none;
  }
  .dock :global(input[type='range']) {
    touch-action: pan-x;
  }
  .stage-row {
    display: flex;
    flex: 1 0 auto;
    align-items: stretch;
    /* the guess list, reveal and ad slots must never squeeze the globe away */
    min-height: max(55vh, 320px);
  }
  .stage {
    flex: 1;
    min-width: 0;
    position: relative; /* the "next globe" frost sits over the globe only, not the side ads */
  }
  .loading,
  .error {
    text-align: center;
    padding: 2rem;
    opacity: 0.75;
  }
  .mode-choice,
  .guess-area {
    padding: 0.75rem 1rem 1rem;
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
  }
  .mode-choice p {
    margin: 0;
    text-align: center;
    opacity: 0.8;
  }
  .mode-buttons {
    display: flex;
    gap: 0.75rem;
    justify-content: center;
  }
  .mode-buttons button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.2rem;
    font: inherit;
    padding: 0.6rem 1.2rem;
    border-radius: 6px;
    border: 1px solid var(--border);
    background: transparent;
    color: var(--text);
    cursor: pointer;
  }
  .mode-buttons button span {
    font-size: 0.7rem;
    opacity: 0.65;
  }
  .guess-slots {
    display: grid;
    grid-template-columns: repeat(6, 4.6rem);
    justify-content: center;
    gap: 0.4rem;
  }
  /* on a phone all six slots stay in one row (it keeps the floating panel short, so the globe gets the room) */
  @media (max-width: 520px) {
    .guess-slots {
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 0.25rem;
      padding: 0 0.75rem;
    }
    .slot {
      height: 3rem;
    }
    .slot-year {
      font-size: 0.8rem;
    }
    .slot-marks {
      font-size: 0.75rem;
    }
  }
  .slot {
    height: 3.4rem;
    border: 1px dashed var(--line);
    border-radius: 6px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.1rem;
  }
  .slot.filled {
    border: 1px solid var(--border);
    background: var(--slot-fill);
  }
  .slot-n {
    opacity: 0.3;
    font-size: 0.85rem;
  }
  .slot-year {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .slot-marks {
    font-size: 0.85rem;
    min-height: 1.1rem;
  }
  .legend {
    margin: 0;
    font-size: 0.7rem;
    text-align: center;
  }
  .report {
    font: inherit;
    font-size: 0.8rem;
    background: none;
    border: none;
    color: inherit;
    opacity: 0.6;
    text-decoration: underline;
    cursor: pointer;
  }
  .guess-input {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    flex-wrap: wrap;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
  .guess-input input[type='range'] {
    flex: 1;
  }
  .guess-input input[type='number'] {
    box-sizing: content-box;
    width: 7ch; /* four digits plus the browser's spinner arrows, which otherwise clip the last digit */
    font: inherit;
    background: transparent;
    border: 1px solid var(--border);
    color: inherit;
    border-radius: 4px;
    padding: 0.2rem 0.4rem;
  }
  .submit:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }
  .submit,
  .share {
    font: inherit;
    padding: 0.5rem 1rem;
    border-radius: 4px;
    border: 1px solid var(--accent);
    background: var(--accent);
    color: #fff;
    cursor: pointer;
    white-space: nowrap;
  }
  .reveal {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    align-items: center;
    text-align: center;
  }
  .reveal-actions {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.5rem;
    width: 100%;
    margin-top: 0.4rem;
  }
  /* the one thing worth doing on this screen: sharing brings in the next players */
  .share.share-main {
    width: min(24rem, 100%);
    padding: 0.95rem 1.5rem;
    font-size: 1.25rem;
    font-weight: 700;
    border-radius: 8px;
    background: var(--accent);
    box-shadow: 0 0 0 1px var(--accent-bright), 0 6px 22px rgba(47, 47, 228, 0.5);
  }
  .share-hint {
    margin: 0;
    font-size: 0.8rem;
    opacity: 0.6;
  }
  .streak {
    margin: 0;
    font-weight: 600;
    color: var(--accent-bright);
  }
  .share-fallback {
    display: block;
    width: min(16rem, 90%);
    margin: 0.6rem auto 0;
    background: var(--slot-fill);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 0.5rem;
    font: inherit;
    font-size: 0.9rem;
    resize: none;
  }
  .share.secondary {
    background: transparent;
    color: var(--text);
    border-color: var(--border);
  }
  .result {
    font-size: 1.1rem;
    font-weight: 600;
    margin: 0;
  }
  .window {
    margin: 0;
    opacity: 0.85;
  }
  .tells {
    list-style: none;
    padding: 0;
    margin: 0;
    font-size: 0.85rem;
    opacity: 0.8;
  }
  .tells a {
    color: inherit;
  }
  .global-stats {
    margin: 0.3rem 0 0;
    font-size: 1.35rem;
    font-weight: 600;
  }
  .global-stats strong {
    color: var(--accent-bright);
    font-size: 1.6rem;
  }

  /* On a phone the slider gets a full-width row of its own: squeezed beside the box and button it
     is ~90px wide, far too coarse to pick one year out of 226 by touch. */
  @media (max-width: 520px) {
    .guess-input input[type='range'] {
      flex: 1 1 100%;
      min-height: 2rem;
    }
    .guess-input input[type='number'] {
      flex: 1;
    }
    .submit {
      flex: 1;
    }
  }
</style>
