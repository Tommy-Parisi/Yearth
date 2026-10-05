export type ReportKind = 'feedback' | 'globe';

export interface ReportContext {
  kind: ReportKind;
  puzzleNumber?: number;
  renderDate?: string;
  window?: { from: string | null; to: string | null };
  tells?: { date: string; text: string }[];
  mode?: 'daily' | 'practice';
}

/** Plain-text report with enough context to find the exact globe again. */
export function buildReport(message: string, ctx: ReportContext): string {
  const lines = [message.trim() || '(no message)', '', '---'];
  lines.push(ctx.kind === 'globe' ? 'Report: this globe looks wrong' : 'Report: general feedback');
  if (ctx.puzzleNumber !== undefined) lines.push(`Puzzle: #${ctx.puzzleNumber}${ctx.mode ? ` (${ctx.mode})` : ''}`);
  if (ctx.renderDate) lines.push(`Globe date: ${ctx.renderDate}`);
  if (ctx.window) lines.push(`Answer window: ${ctx.window.from ?? '?'} to ${ctx.window.to ?? '?'}`);
  for (const t of ctx.tells ?? []) lines.push(`Tell: ${t.date} ${t.text}`);
  return lines.join('\n');
}

/**
 * Where a report goes. No backend exists yet, so this is configuration:
 * VITE_FEEDBACK_URL can be a mailto: address or any URL that accepts a
 * `body` query parameter (e.g. a GitHub "new issue" link). Null when unset;
 * callers fall back to copying the report rather than pretend it was sent.
 */
export function feedbackLink(report: string, ctx: ReportContext, base = import.meta.env.VITE_FEEDBACK_URL as string | undefined): string | null {
  if (!base) return null;
  const subject = ctx.kind === 'globe' ? `Yearth: globe looks wrong${ctx.renderDate ? ` (${ctx.renderDate})` : ''}` : 'Yearth feedback';
  const query = `subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(report)}`;
  if (base.startsWith('mailto:')) return `${base}${base.includes('?') ? '&' : '?'}${query}`;
  // `title` is the GitHub-issue name for the subject; harmless elsewhere
  return `${base}${base.includes('?') ? '&' : '?'}title=${encodeURIComponent(subject)}&body=${encodeURIComponent(report)}`;
}
