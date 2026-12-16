import "@mantine/core/styles.css";
// Fonts (SIL Open Font License), bundled so the app works offline and within its CSP.
import "@fontsource/alegreya-sans/400.css";
import "@fontsource/alegreya-sans/500.css";
import "@fontsource/alegreya-sans/700.css";
import "@fontsource/cinzel/700.css";
import "@fontsource/eb-garamond/400-italic.css";
import "./app.css";

import { MantineProvider } from "@mantine/core";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { cssVariablesResolver, theme } from "./theme";
import { takeToken } from "./token";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MantineProvider theme={theme} forceColorScheme="dark" cssVariablesResolver={cssVariablesResolver}>
      <App token={takeToken()} />
    </MantineProvider>
  </StrictMode>,
);
