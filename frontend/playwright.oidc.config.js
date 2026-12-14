import { defineConfig } from "@playwright/test";
import platform from "./playwright.platform.config.js";

export default defineConfig({
  ...platform,
  outputDir: "../.tools/oidc-browser",
  reporter: [
    ["list"],
    ["json", { outputFile: "../reports/frontend-oidc-browser-tests.json" }],
  ],
});
