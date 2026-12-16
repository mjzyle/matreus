// Small decorative drawings for the "Elder Sky" theme, drawn from scratch as
// inline SVG so they take the theme's colors and need no image files.
// Both are hidden from screen readers: they decorate, they don't inform.

import { elderSky } from "./theme";

/** A compass-rose crest for the header. */
export function Crest() {
  return (
    <svg width="40" height="40" viewBox="0 0 42 42" aria-hidden="true">
      <circle cx="21" cy="21" r="17" fill="none" stroke={elderSky.gilt} strokeWidth="1" />
      <circle cx="21" cy="21" r="12" fill="none" stroke="#433d7c" strokeWidth="1" />
      <path
        d="M21 2l3 16-3 3-3-3zM21 40l-3-16 3-3 3 3zM2 21l16-3 3 3-3 3zM40 21l-16 3-3-3 3-3z"
        fill={elderSky.gilt}
      />
      <circle cx="21" cy="21" r="2" fill={elderSky.gold} />
    </svg>
  );
}

/** An interlaced knot between two rules, to close a page. */
export function KnotDivider() {
  return (
    <svg
      width="300"
      height="20"
      viewBox="0 0 300 20"
      aria-hidden="true"
      style={{ display: "block", margin: "32px auto 8px", maxWidth: "70%" }}
    >
      <path d="M0 10h110M190 10h110" stroke={elderSky.gilt} strokeWidth="1" />
      <path d="M118 10c8-10 16-10 24 0s16 10 24 0 16-10 24 0" fill="none" stroke={elderSky.gilt} strokeWidth="1.2" />
      <path d="M118 10c8 10 16 10 24 0s16-10 24 0 16 10 24 0" fill="none" stroke={elderSky.gilt} strokeWidth="1.2" />
      <circle cx="150" cy="10" r="2.4" fill={elderSky.gold} />
    </svg>
  );
}
