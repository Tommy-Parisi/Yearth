import { groupCounters, parseEvent, publicStats, summarize, type Row } from './events';

interface Env {
  DB: D1Database;
  ADMIN_TOKEN: string;
  /** per-visitor limit on POST /event, set in wrangler.toml */
  LIMITER: { limit(options: { key: string }): Promise<{ success: boolean }> };
}

const MAX_BODY_BYTES = 1000;

const ALLOWED_ORIGINS = new Set(['https://yearth.fun', 'https://www.yearth.fun', 'http://localhost:5173', 'http://localhost:4173']);

function cors(req: Request): Record<string, string> {
  const origin = req.headers.get('Origin') ?? '';
  return ALLOWED_ORIGINS.has(origin) ? { 'Access-Control-Allow-Origin': origin, Vary: 'Origin' } : { Vary: 'Origin' };
}

const json = (req: Request, body: unknown, status = 200, extra: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'X-Content-Type-Options': 'nosniff', ...cors(req), ...extra } });

function timingSafeEqual(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const x = enc.encode(a);
  const y = enc.encode(b);
  if (x.length !== y.length) return false;
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);

    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors(req), 'Access-Control-Allow-Methods': 'GET, POST', 'Access-Control-Allow-Headers': 'Content-Type' } });

    if (req.method === 'POST' && url.pathname === '/event') {
      // Only the game's own pages may report. This is not security (a script can fake the header), it just
      // keeps stray browser traffic out; the payload checks below are what bound the damage.
      if (!ALLOWED_ORIGINS.has(req.headers.get('Origin') ?? '')) return json(req, { error: 'origin' }, 403);
      // A real report is a couple of hundred bytes. Refuse anything bigger before reading it.
      if (Number(req.headers.get('Content-Length') ?? 0) > MAX_BODY_BYTES) return json(req, { error: 'too large' }, 413);
      // Per visitor, so a script can't flood the database (and use up its free daily write allowance).
      const { success } = await env.LIMITER.limit({ key: req.headers.get('CF-Connecting-IP') ?? 'unknown' });
      if (!success) return json(req, { error: 'slow down' }, 429, { 'Retry-After': '60' });
      let raw: unknown;
      try {
        const text = await req.text();
        if (text.length > MAX_BODY_BYTES) return json(req, { error: 'too large' }, 413);
        raw = JSON.parse(text);
      } catch {
        return json(req, { error: 'bad json' }, 400);
      }
      const ev = parseEvent(raw);
      if (!ev) return json(req, { error: 'bad event' }, 400);

      const bump = (puzzle: number, metric: string, bucket: string) =>
        env.DB.prepare('INSERT INTO counters (puzzle, metric, bucket, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(puzzle, metric, bucket) DO UPDATE SET n = n + 1').bind(puzzle, metric, bucket);

      if (ev.type === 'start') {
        await env.DB.prepare('INSERT INTO puzzle_stats (puzzle, starts) VALUES (?1, 1) ON CONFLICT(puzzle) DO UPDATE SET starts = starts + 1').bind(ev.puzzle).run();
      } else if (ev.type === 'tally') {
        await bump(ev.puzzle, ev.tally.metric, ev.tally.bucket).run();
      } else {
        const g = `g${ev.guesses}`;
        const b = `b${ev.bucket}`;
        // g and b come from validated integers, never from the request text
        const main = env.DB.prepare(
          `INSERT INTO puzzle_stats (puzzle, finishes, losses, ${b}${ev.won ? `, ${g}` : ''}) VALUES (?1, 1, ?2, 1${ev.won ? ', 1' : ''})
           ON CONFLICT(puzzle) DO UPDATE SET finishes = finishes + 1, losses = losses + ?2, ${b} = ${b} + 1${ev.won ? `, ${g} = ${g} + 1` : ''}`,
        ).bind(ev.puzzle, ev.won ? 0 : 1);
        await env.DB.batch([main, ...ev.tallies.map((t) => bump(ev.puzzle, t.metric, t.bucket))]);
      }
      return json(req, { ok: true }, 202);
    }

    const m = url.pathname.match(/^\/puzzles\/(\d+)\/stats$/);
    if (req.method === 'GET' && m) {
      const puzzle = Number(m[1]);
      const row = await env.DB.prepare('SELECT * FROM puzzle_stats WHERE puzzle = ?1').bind(puzzle).first<Row>();
      // a minute of caching keeps a busy day cheap
      return json(req, publicStats(row, puzzle), 200, { 'Cache-Control': 'public, max-age=60' });
    }

    if (req.method === 'GET' && url.pathname === '/admin/summary') {
      const auth = req.headers.get('Authorization') ?? '';
      if (!env.ADMIN_TOKEN || !timingSafeEqual(auth, `Bearer ${env.ADMIN_TOKEN}`)) return json(req, { error: 'unauthorized' }, 401);
      const { results } = await env.DB.prepare('SELECT * FROM puzzle_stats ORDER BY puzzle DESC LIMIT 60').all<Row>();
      const days = results.map((r) => r.puzzle);
      const { results: counterRows } = await env.DB.prepare(
        `SELECT puzzle, metric, bucket, n FROM counters WHERE puzzle = 0 OR puzzle IN (${days.map(() => '?').join(',') || 'NULL'})`,
      ).bind(...days).all<{ puzzle: number; metric: string; bucket: string; n: number }>();
      const counters = groupCounters(counterRows);
      // puzzle 0 holds the measures that aren't about one puzzle (practice rounds)
      return json(req, { days: summarize(results, counters), overall: counters[0] ?? {} }, 200, { 'Cache-Control': 'no-store' });
    }

    return json(req, { error: 'not found' }, 404);
  },
};
