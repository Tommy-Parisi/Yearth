/** Whether the ad slots are shown at all. Consent is not handled here: when ads go live it comes from Google's own
 * certified consent message (AdSense > Privacy & messaging), which also supplies the way to reopen a choice. It switches on when an
 * ad network is configured (VITE_ADSENSE_CLIENT); until then a visitor shouldn't see empty "Ad space" boxes. The dev server shows it regardless, so the slots stay testable. */
export function adsAreOn(env: { VITE_ADSENSE_CLIENT?: string; DEV?: boolean } = import.meta.env): boolean {
  return Boolean(env.VITE_ADSENSE_CLIENT) || Boolean(env.DEV);
}
