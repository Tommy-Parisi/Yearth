import { describe, expect, it } from 'vitest';
import { unseal } from './seal';

// Produced by pipeline/seal.py: seal(payload, 7). If this fails, the Python and TypeScript
// halves have drifted apart and every puzzle would fail to load.
const VECTOR =
  'tzfGAeRxT6YHS8pW4icM0gvxnXCkiC-8ez35bcN-7eqTPd0WXtKd9gcDg2TlASAsPzK69XFvNmMPE0nfnJqLOGUAUjGzd52VpuXJx6gmPduG_3yFFHRLFQ4SU6uyoiEbaHs2f1KApaEwOAOqOjEieO9yJ92XALATFhnna28';

describe('unseal', () => {
  it('decodes what the Python pipeline sealed', () => {
    expect(unseal(VECTOR, 7)).toEqual({
      render_date: '1962-01-01',
      tells: [{ date: '1962', text: 'Ruanda-Urundi ends' }],
      window: { from: '1962', to: '1962-07-01' },
    });
  });

  it('is keyed by puzzle number: the wrong number does not decode', () => {
    expect(() => unseal(VECTOR, 8)).toThrow();
  });
});
