<script lang="ts">
  import { buildReport, feedbackLink, type ReportContext } from './report';

  let { context, onClose }: { context: ReportContext; onClose: () => void } = $props();

  let message = $state('');
  let notice = $state<string | null>(null);

  const isGlobe = $derived(context.kind === 'globe');

  async function send() {
    const report = buildReport(message, context);
    const link = feedbackLink(report, context);
    if (link) {
      window.open(link, '_blank', 'noopener');
      onClose();
      return;
    }
    // No destination configured (see report.ts): don't pretend it was sent.
    try {
      await navigator.clipboard.writeText(report);
      notice = 'No feedback destination is set up yet, so your note was copied to the clipboard instead.';
    } catch {
      notice = 'No feedback destination is set up yet, and the clipboard is unavailable.';
    }
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onClose()} />

<div class="overlay" onclick={onClose} role="presentation">
  <div
    class="modal"
    onclick={(e) => e.stopPropagation()}
    onkeydown={(e) => e.stopPropagation()}
    role="dialog"
    tabindex="-1"
    aria-label={isGlobe ? 'Report a problem with this globe' : 'Send feedback'}
  >
    <h2>{isGlobe ? 'Is this globe wrong?' : 'Feedback'}</h2>
    <p class="help">
      {#if isGlobe}
        Tell us what looks off (a missing country, a wrong border or name). The globe's date is included automatically.
      {:else}
        Bugs, ideas, anything. {context.renderDate ? "This globe's date is included automatically." : ''}
      {/if}
    </p>
    <textarea bind:value={message} rows="5" placeholder={isGlobe ? 'e.g. Germany has no French zone' : 'What would you like to tell us?'}></textarea>
    {#if notice}<p class="notice">{notice}</p>{/if}
    <div class="actions">
      <button onclick={onClose}>{notice ? 'Close' : 'Cancel'}</button>
      {#if !notice}<button class="primary" onclick={send}>Send</button>{/if}
    </div>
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
    padding: 1.25rem;
    width: min(26rem, 92vw);
    color: var(--text);
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
  }
  h2 {
    margin: 0;
    font-size: 1.1rem;
  }
  .help,
  .notice {
    margin: 0;
    font-size: 0.8rem;
    opacity: 0.75;
  }
  .notice {
    opacity: 1;
    color: var(--accent-bright);
  }
  textarea {
    font: inherit;
    font-size: 0.9rem;
    background: transparent;
    color: inherit;
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.5rem;
    resize: vertical;
  }
  .actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
  }
  .actions button {
    font: inherit;
    padding: 0.4rem 0.9rem;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  .actions .primary {
    background: var(--text);
    border-color: var(--text);
    color: var(--bg);
  }
</style>
