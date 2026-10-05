/** Whether the ad machinery (consent banner, ad slots, "Ad choices" link) is shown at all. It switches on when an
 * ad network is configured (VITE_ADSENSE_CLIENT); until then a launch-day visitor shouldn't be asked to consent to
 * ads that don't exist or see empty "Ad space" boxes. The dev server shows it regardless, so the slots stay testable. */
export function adsAreOn(env: { VITE_ADSENSE_CLIENT?: string; DEV?: boolean } = import.meta.env): boolean {
  return Boolean(env.VITE_ADSENSE_CLIENT) || Boolean(env.DEV);
}

export type ConsentChoice = 'accepted' | 'declined';

const CONSENT_KEY = 'yearth:ad-consent';

/** Fired on window whenever the stored choice changes or is reopened, so the banner and ad slots stay in step. */
export const CONSENT_EVENT = 'yearth:consent-changed';

function announce(): void {
  window.dispatchEvent(new Event(CONSENT_EVENT));
}

// EU/UK visitors need an affirmative choice before any ad network loads;
// everyone else doesn't legally need the prompt, but showing it to nobody
// vs. everybody is a geo-IP call this client-side code can't make, so for
// now the banner shows for all visitors until that's wired up server-side.
export function getConsent(): ConsentChoice | null {
  try {
    return localStorage.getItem(CONSENT_KEY) as ConsentChoice | null;
  } catch {
    return null;
  }
}

export function setConsent(choice: ConsentChoice): void {
  try {
    localStorage.setItem(CONSENT_KEY, choice);
  } catch {
    // best-effort
  }
  announce();
}

/** "Ad choices" in the footer: forget the choice and ask again. Ad slots unmount straight away. */
export function reopenConsent(): void {
  try {
    localStorage.removeItem(CONSENT_KEY);
  } catch {
    // best-effort
  }
  announce();
}
