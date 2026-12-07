import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import path from "node:path";
import { pathToFileURL } from "node:url";

const DIST_HTML_URL = pathToFileURL(
  path.resolve(__dirname, "../../app/web-arena-ui/dist/index.html")
).toString();

test.describe("Virtual Trading & AI Literacy Arena E2E & WCAG 2.2 AA", () => {
  test("verifies trading, coach Article 50, static hint, stale banner, HITL, stop-button, and axe WCAG 2.2 AA", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        consoleErrors.push(msg.text());
      }
    });
    page.on("pageerror", (err) => {
      consoleErrors.push(err.message);
    });

    await page.goto(DIST_HTML_URL);

    await expect(page.locator("#app-title")).toHaveText(
      "Virtual Trading & AI Financial-Literacy Arena"
    );

    // WCAG 2.5.3 Label in Name on theme and locale toggles
    const themeToggle = page.locator("#theme-toggle");
    await expect(themeToggle).toHaveText("Dark");
    await expect(themeToggle).toHaveAttribute("aria-label", /Dark/);

    const localeToggle = page.locator("#locale-toggle");
    await expect(localeToggle).toHaveText("en-US");
    await expect(localeToggle).toHaveAttribute("aria-label", /en-US/);

    // 1. Paper Trading tab: submit synthetic paper order
    await expect(page.locator("#tab-trading")).toHaveAttribute("aria-selected", "true");
    await page.locator("#order-ticker").selectOption("VRTX-SIM");
    await page.locator("#order-qty").fill("10");
    await page.locator("#order-price").fill("10250");
    await page.locator("#submit-order-btn").click();
    await expect(page.locator("#status-live")).toContainText("VRTX-SIM");
    await expect(page.locator("#status-live")).toContainText("settled in");

    // 2. Stale Redis cache banner (aria-live="polite")
    const staleBanner = page.locator("#stale-banner");
    await expect(staleBanner).toHaveAttribute("aria-live", "polite");
    await page.locator("#stale-toggle").click();
    await expect(staleBanner).toBeVisible();
    await expect(staleBanner).toContainText("Regional Redis cache fallback active");

    // 3. Leaderboard & Academy tabs
    await page.locator("#tab-leaderboard").click();
    await expect(page.locator("#panel-view")).toContainText("Sub-Second Cohort Leaderboard");
    await page.locator("#tab-academy").click();
    await expect(page.locator("#panel-view")).toContainText("academy.example.com");

    // 4. AI Coach tab: Article 50 banner and < 200 ms static hint notice
    await page.locator("#tab-coach").click();
    await expect(page.locator("#panel-view")).toContainText(
      "EU AI Act Article 50 Transparency & Non-Advisory Notice"
    );
    await page.locator("#coach-static-btn").click();
    await expect(page.locator("#panel-view")).toContainText(
      "Instant Safe Static Hint Active (< 200 ms)"
    );

    // 5. Instructor HITL & AI Stop-Button Console
    await page.locator("#tab-moderator").click();
    await page.locator("#mfa-verify-btn").click();
    await expect(page.locator("#status-live")).toContainText("Moderator MFA verified");
    await page.locator('[data-hitl-approve="hitl-20261207-01"]').click();
    await expect(page.locator("#status-live")).toContainText("APPROVED_RELEASE");

    await page.locator("#ai-stop-btn").click();
    const stopBanner = page.locator("#stop-assertive-live");
    await expect(stopBanner).toHaveAttribute("aria-live", "assertive");
    await expect(stopBanner).toBeVisible();
    await expect(stopBanner).toContainText("HALTED");

    // 6. WCAG 2.2 AA axe-core scan in dark theme
    const darkScan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const darkBlocking = darkScan.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(darkBlocking).toEqual([]);

    // 7. Toggle to light theme, verify WCAG 2.5.3 label-in-name, and re-run axe scan
    await themeToggle.click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await expect(themeToggle).toHaveText("Light");
    await expect(themeToggle).toHaveAttribute("aria-label", /Light/);

    const lightScan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const lightBlocking = lightScan.violations.filter(
      (v) => v.impact === "critical" || v.impact === "serious"
    );
    expect(lightBlocking).toEqual([]);

    // 8. Locale toggle WCAG 2.5.3 label-in-name
    await localeToggle.click();
    const localeText = (await localeToggle.textContent())?.trim() ?? "";
    expect(localeText).toContain("pséûdô-én");
    const localeAriaLabel = (await localeToggle.getAttribute("aria-label")) ?? "";
    expect(localeAriaLabel).toContain(localeText);

    expect(consoleErrors).toEqual([]);
  });

  test("supports full keyboard navigation with zero keyboard traps", async ({ page }) => {
    await page.goto(DIST_HTML_URL);

    const visitedIds: string[] = [];
    for (let i = 0; i < 12; i += 1) {
      await page.keyboard.press("Tab");
      const activeId = await page.evaluate(() => {
        const el = document.activeElement;
        return el ? el.id || el.tagName : "";
      });
      if (activeId) {
        visitedIds.push(activeId);
      }
    }

    const uniqueVisited = new Set(visitedIds);
    expect(uniqueVisited.size).toBeGreaterThanOrEqual(6);
    expect(visitedIds).toContain("skip-link");
    expect(visitedIds).toContain("theme-toggle");
    expect(visitedIds).toContain("locale-toggle");
    expect(visitedIds).toContain("tab-trading");
  });
});
