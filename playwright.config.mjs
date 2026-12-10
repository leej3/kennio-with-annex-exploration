import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./experiments/kenn-lifecycle",
  testMatch: ["forge-move.spec.mjs", "forge-create.spec.mjs"],
  outputDir: "./results/local/playwright",
  reporter: "list",
  timeout: 60_000,
});
