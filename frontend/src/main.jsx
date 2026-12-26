import React from "react";
import { createRoot } from "react-dom/client";
// Fonts are served by the app itself, so no request goes to a font service.
import "@fontsource/figtree/400.css";
import "@fontsource/figtree/600.css";
import "@fontsource/figtree/700.css";
import "@fontsource/silkscreen/400.css";
import "@fontsource/mukta/400.css";
import "@fontsource/mukta/600.css";
import App from "./App.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
