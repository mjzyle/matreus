import "@mantine/core/styles.css";
import "./app.css";

import { createTheme, MantineProvider } from "@mantine/core";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { takeToken } from "./token";

const theme = createTheme({
  primaryColor: "grape",
  fontFamily: "Segoe UI, system-ui, sans-serif",
  headings: { fontFamily: "Georgia, 'Times New Roman', serif" },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="auto">
      <App token={takeToken()} />
    </MantineProvider>
  </StrictMode>,
);
