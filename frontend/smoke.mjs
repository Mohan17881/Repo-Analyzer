import { preview } from "vite";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const server = await preview({ preview: { host: "127.0.0.1" } });
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
try {
  const page = await browser.newPage({
    permissions: ["clipboard-read", "clipboard-write"],
  });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  let status = 200;
  await page.route("**/analyze", async (route) => {
    const { url } = route.request().postDataJSON();
    const go = url.endsWith("/go");
    const paths = go
      ? ["src", "src/main.go", "go.mod"]
      : ["src", "src/app.py", "requirements.txt"];
    await new Promise((resolve) => setTimeout(resolve, 350));
    await route.fulfill({
      status,
      json:
        status !== 200
          ? { detail: { retry_after_seconds: 25 } }
          : {
              repo: {
                full_name: go ? "sample/go" : "sample/python",
                name: go ? "go" : "python",
                description:
                  "Example repository for testing the report layout.",
                language: go ? "Go" : "Python",
                stars: 8,
                forks: 2,
                default_branch: "main",
              },
              remaining_requests: 2,
              rate_limit: 3,
              detected: {
                languages: [go ? "Go" : "Python"],
                frameworks: go ? [] : ["Flask"],
                manifests: [paths[2]],
              },
              folder_structure: paths,
              contents: paths.map((path, i) => ({
                path,
                type: i ? "file" : "dir",
              })),
              run_locally: ["git clone <repo-url> && cd <repo-folder>"],
              ai_report:
                '## Overview\n\nA test project.\n\n|File|Description|\n|---|---|\n|README|Guide|\n\n```python\nprint("hello")\n```',
            },
    });
  });
  const check = async () =>
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      page.viewportSize().width,
    );
  for (const width of [360, 390, 768, 1024, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 700 ? 844 : 900 });
    await page.emulateMedia({
      reducedMotion: width === 360 ? "reduce" : "no-preference",
    });
    await page.goto(server.resolvedUrls.local[0]);
    await page.waitForSelector("form");
    await page.waitForTimeout(1150);
    await check();
    const shot = async (name) => {
      if (process.env.SHOTS && [390, 1440].includes(width))
        await page.screenshot({
          path: process.env.SHOTS + "/" + name + width + ".png",
          fullPage: true,
        });
    };
    await shot("landing");
    const input = page.locator("form input");
    await input.fill("bad");
    await input.press("Enter");
    await page.waitForSelector("[role=alert]");
    await page
      .getByText(width % 3 ? "golang/go" : "pallets/flask", { exact: true })
      .click();
    await input.press("Enter");
    await page.waitForSelector(".loading");
    await page.waitForSelector("table");
    assert.equal(await page.locator(".markdown details").count(), 1);
    await page.locator('nav a[href="#files"]').click();
    await page.getByText("Expand all").click();
    await page.locator(".tree a").first().waitFor();
    await page.locator("input[type=search]").fill("main");
    await page.locator("input[type=search]").fill("");
    await page.evaluate(() =>
      window.scrollTo({ top: document.body.scrollHeight, behavior: "instant" }),
    );
    await page.waitForTimeout(600);
    await check();
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await page.waitForTimeout(600);
    await page.locator("input[type=search]").blur();
    await page.locator("#architecture").scrollIntoViewIfNeeded();
    await page.waitForTimeout(600);
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await shot("report");
    await page.getByText("Copy summary").click();
    await page.getByText("Copied").waitFor();
    await page.getByText("New analysis").click();
    console.log(width, "passed");
  }
  for (status of [429, 503]) {
    await page.locator("form input").fill("github.com/sample/go");
    await page.locator("form input").press("Enter");
    await page
      .getByText(status === 429 ? /25 seconds/ : /service unavailable/)
      .waitFor();
  }
  assert.deepEqual(errors, []);
  console.log("error states passed");
} finally {
  await browser.close();
  await server.close();
}
