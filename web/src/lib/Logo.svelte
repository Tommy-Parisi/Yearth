<!-- The wordmark: Roman capitals with wide spacing, the Y in the accent color (Y + EARTH). Text, not an image, so it
     stays crisp, selectable and readable by screen readers. -->
<h1 class="logo" aria-label="Yearth"><span class="y" aria-hidden="true">Y</span><span aria-hidden="true">EARTH</span></h1>

<style>
  .logo {
    margin: 0;
    font-family: var(--font-display);
    font-weight: 700;
    font-size: clamp(1.7rem, 5.5vw, 2.7rem);
    line-height: 1;
    letter-spacing: 0.34em;
    /* letter-spacing trails the last letter, so shift right by the same amount to center the word optically */
    padding-left: 0.34em;
    color: var(--text);
    text-shadow: 0 2px 0 rgba(0, 0, 0, 0.22);
    position: relative;
  }
  .y {
    color: var(--accent-bright);
  }
  /* a hairline of the accent color under the word, fading at both ends */
  .logo::after {
    content: '';
    display: block;
    width: 62%;
    height: 1px;
    margin: 0.55rem auto 0;
    background: linear-gradient(90deg, transparent, var(--accent), transparent);
  }
</style>
