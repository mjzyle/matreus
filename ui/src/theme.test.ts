import { describe, expect, it } from "vitest";

import { elderSky, theme } from "./theme";

// WCAG relative luminance and contrast ratio, so the theme can't drift into
// text that's too faint to read at the table.
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const linear = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b);
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("Elder Sky theme", () => {
  it("has ten shades in every custom color", () => {
    for (const name of ["dark", "gold", "moon"]) {
      expect(theme.colors?.[name]).toHaveLength(10);
    }
  });

  it("keeps text readable on the page and on panels (WCAG AA, 4.5:1)", () => {
    const panel = theme.colors!.dark![6];
    for (const text of [elderSky.text, elderSky.dimmed, elderSky.heading, elderSky.moon, elderSky.error]) {
      expect(contrast(text, elderSky.page)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(text, panel)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps dark text readable on gold buttons", () => {
    expect(contrast(theme.colors!.dark![9], elderSky.gold)).toBeGreaterThanOrEqual(4.5);
  });
});
