// "Elder Sky": the app's look. A wizard's observatory at night: indigo sky,
// gilt frames with a carved bevel, gold for actions, moon-teal for good news.
//
// Dark only, on purpose: the app is the DM's private workspace, and it should
// feel like a different room from the (parchment-colored) public wiki.
//
// Fonts are bundled from @fontsource (all SIL Open Font License), because the
// app's content security policy only loads fonts from the app itself.
// Ornaments (stars, corner scrolls, the crest) are CSS and SVG in this repo.

import {
  Button,
  Card,
  createTheme,
  Input,
  Table,
  Tabs,
  type CSSVariablesResolver,
  type MantineColorsTuple,
} from "@mantine/core";

// Mantine's dark palette, lightest to darkest. Mantine uses [0] for text,
// [2] for dimmed text, [4] for borders, [6] for inputs and cards, [7] for the page.
const sky: MantineColorsTuple = [
  "#ece6ff", // 0 text
  "#d6d0f5", // 1
  "#b8b0de", // 2 dimmed text
  "#8a82c0", // 3
  "#433d7c", // 4 borders, hairlines
  "#2f2a5c", // 5 hover
  "#28244b", // 6 cards, inputs
  "#201d3e", // 7 page
  "#151330", // 8 wells (sunken fields)
  "#0c0a1c", // 9 header band
];

// Gold for buttons, the active tab, and numbers. [4] is the main shade.
const gold: MantineColorsTuple = [
  "#fff8e6", "#fdedc7", "#f9dd9c", "#f5cf7f", "#f2c46d",
  "#e0ae52", "#c99a45", "#a67c33", "#7f5e25", "#5a4218",
];

// Moon-teal for success and quiet highlights.
const moon: MantineColorsTuple = [
  "#e6fbf8", "#c4f4ec", "#a0ede0", "#7fe3d2", "#5fd3c0",
  "#43b9a6", "#329583", "#237263", "#165046", "#0b302a",
];

/** The colors the rest of the app (and app.css) refers to by name. */
export const elderSky = {
  page: "#121026",
  text: sky[0],
  dimmed: sky[2],
  heading: "#fff3d6",
  gilt: "#d4a850",
  gold: gold[4],
  moon: moon[3],
  error: "#ffb3a6",
} as const;

export const theme = createTheme({
  colors: { dark: sky, gold, moon },
  primaryColor: "gold",
  primaryShade: { light: 6, dark: 4 },
  autoContrast: true, // dark text on gold buttons
  defaultRadius: "sm",
  fontFamily: "'Alegreya Sans', 'Segoe UI', system-ui, sans-serif",
  fontFamilyMonospace: "Consolas, 'Cascadia Mono', monospace",
  headings: {
    fontFamily: "Cinzel, Georgia, serif",
    fontWeight: "700",
  },
  // The frames, bevels, and glows are plain CSS classes in app.css.
  components: {
    Card: Card.extend({ classNames: { root: "es-panel" }, defaultProps: { padding: "lg" } }),
    Button: Button.extend({ classNames: { root: "es-button" } }),
    Tabs: Tabs.extend({ classNames: { tab: "es-tab" } }),
    Input: Input.extend({ classNames: { input: "es-input" } }),
    Table: Table.extend({ classNames: { th: "es-th" } }),
  },
});

/** Error red tuned to read on indigo (Mantine's default is too dark here). */
export const cssVariablesResolver: CSSVariablesResolver = () => ({
  variables: {},
  light: {},
  dark: {
    "--mantine-color-error": elderSky.error,
    "--mantine-color-body": elderSky.page,
  },
});
