import { describe, expect, it } from 'vitest';
import { buildReport, feedbackLink } from './report';

describe('buildReport', () => {
  it('includes the globe date, window and tells so the globe can be found again', () => {
    const text = buildReport('Germany is missing', {
      kind: 'globe',
      puzzleNumber: 3,
      renderDate: '1948-01-01',
      window: { from: '1947-12-30', to: '1948-01-04' },
      tells: [{ date: '1948-01-04', text: 'Something ends' }],
    });
    expect(text).toContain('Germany is missing');
    expect(text).toContain('this globe looks wrong');
    expect(text).toContain('Globe date: 1948-01-01');
    expect(text).toContain('Tell: 1948-01-04 Something ends');
  });

  it('copes with an empty message and no puzzle context', () => {
    expect(buildReport('  ', { kind: 'feedback' })).toContain('(no message)');
  });
});

describe('feedbackLink', () => {
  const ctx = { kind: 'feedback' as const };
  it('is null when no destination is configured', () => {
    // an empty destination (not `undefined`, which would fall back to the configured address)
    expect(feedbackLink('hi', ctx, '')).toBeNull();
  });
  it('builds a mailto link', () => {
    const link = feedbackLink('hi there', ctx, 'mailto:team@example.com')!;
    expect(link.startsWith('mailto:team@example.com?subject=')).toBe(true);
    expect(link).toContain('body=hi%20there');
  });
  it('appends to a URL that already has a query string', () => {
    expect(feedbackLink('x', ctx, 'https://example.com/new?labels=bug')).toContain('?labels=bug&title=');
  });
});
