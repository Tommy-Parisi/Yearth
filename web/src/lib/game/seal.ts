// Mirror of pipeline/seal.py -- keep the two in sync (both are tested against the same
// fixed vector). Light obfuscation so the answer and the globe's date aren't readable at a
// glance in the puzzle JSON; it is not security, the client has to decode it.

const SALT = 'yearth-v1';

function seed(n: number): number {
  let h = 0x811c9dc5;
  for (const byte of new TextEncoder().encode(`${SALT}:${n}`)) {
    h = Math.imul(h ^ byte, 0x01000193) >>> 0;
  }
  return h;
}

/** mulberry32 seeded from the puzzle number; yields one byte at a time. */
function* keystream(n: number): Generator<number> {
  let a = seed(n);
  for (;;) {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1) >>> 0;
    t = (t ^ (t + Math.imul(t ^ (t >>> 7), t | 61))) >>> 0;
    yield ((t ^ (t >>> 14)) >>> 0) & 0xff;
  }
}

export function unseal<T>(sealed: string, n: number): T {
  const b64 = sealed.replace(/-/g, '+').replace(/_/g, '/');
  const raw = Uint8Array.from(atob(b64 + '='.repeat((4 - (b64.length % 4)) % 4)), (c) => c.charCodeAt(0));
  const stream = keystream(n);
  const bytes = raw.map((b) => b ^ (stream.next().value as number));
  return JSON.parse(new TextDecoder().decode(bytes)) as T;
}
