import fs from "node:fs/promises";
import path from "node:path";
import { chromium } from "@playwright/test";
import puppeteer from "puppeteer-core";
import { startFlow } from "lighthouse";

const url = process.env.PREVIEW_URL || "http://localhost:4173";
const api = process.env.API_URL || "http://localhost:8000";
const response = await fetch(`${api}/auth/token`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username: "viewer", password: "pressline-demo" }),
});
if (!response.ok) throw new Error("Could not authenticate Lighthouse demo");
const { access_token } = await response.json();
const browser = await puppeteer.launch({
  executablePath: chromium.executablePath(),
  headless: true,
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage();
  await page.evaluateOnNewDocument((token) => {
    sessionStorage.setItem("token", token);
    sessionStorage.setItem("role", "viewer");
  }, access_token);
  const flow = await startFlow(page, {
    name: "Authenticated plant overview",
    config: {
      extends: "lighthouse:default",
      settings: {
        onlyCategories: ["performance"],
        formFactor: "desktop",
        throttling: {
          rttMs: 40,
          throughputKbps: 10240,
          cpuSlowdownMultiplier: 1,
        },
        screenEmulation: {
          mobile: false,
          width: 1350,
          height: 940,
          deviceScaleFactor: 1,
          disabled: false,
        },
      },
    },
  });
  const failures = [];
  page.on("response", (response) => {
    if (response.url().includes("/api/") && response.status() >= 400)
      failures.push(response.url());
  });
  await flow.navigate(url);
  await page.waitForFunction(
    () => document.querySelector("h1")?.textContent === "Plant overview",
  );
  if (failures.length)
    throw new Error(`Overview API errors: ${failures.join(", ")}`);
  const result = await flow.createFlowResult();
  const score = result.steps[0].lhr.categories.performance.score;
  await fs.mkdir(path.resolve("../artifacts"), { recursive: true });
  await fs.writeFile(
    "../artifacts/lighthouse.html",
    await flow.generateReport(),
  );
  await fs.writeFile(
    "../artifacts/lighthouse.json",
    JSON.stringify(result.steps[0].lhr, null, 2),
  );
  console.log(
    JSON.stringify({
      url,
      performance: score,
      report: "artifacts/lighthouse.html",
    }),
  );
  if (score < 0.9) process.exitCode = 1;
} finally {
  await browser.close();
}
