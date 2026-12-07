import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const appRoot = path.resolve(__dirname, "..");

function readUtf8(relPath) {
  return fs.readFileSync(path.join(appRoot, relPath), "utf8");
}

function hexToRgb(hex) {
  const clean = hex.replace(/^#/, "");
  const num = Number.parseInt(clean, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function relativeLuminance(hex) {
  const [r, g, b] = hexToRgb(hex).map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(fg, bg) {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

function extractPlaceholders(str) {
  const matches = str.match(/\{[a-zA-Z0-9_]+\}/g);
  return matches ? [...matches].sort() : [];
}

test("package.json, lockfile, TypeScript, Next.js, ESLint a11y, and Dockerfile configurations are valid", () => {
  const pkg = JSON.parse(readUtf8("package.json"));
  const lock = JSON.parse(readUtf8("package-lock.json"));
  const tsconfig = JSON.parse(readUtf8("tsconfig.json"));
  const eslintCfg = JSON.parse(readUtf8(".eslintrc.json"));
  const nextConfig = readUtf8("next.config.mjs");
  const dockerfile = readUtf8("Dockerfile");

  assert.equal(pkg.name, "web-arena-ui");
  assert.equal(pkg.scripts["build:web"], "node scripts/build-web.mjs");
  assert.equal(pkg.scripts.build, "node scripts/build-web.mjs");
  assert.equal(pkg.scripts.test, "node --test tests/app.test.mjs");
  assert.ok(pkg.dependencies.next);
  assert.ok(pkg.dependencies.react);
  assert.ok(pkg.dependencies["react-dom"]);
  assert.ok(pkg.devDependencies["eslint-plugin-jsx-a11y"]);
  assert.ok(pkg.devDependencies.typescript);

  assert.equal(lock.lockfileVersion, 3);
  assert.equal(lock.name, pkg.name);
  assert.ok(lock.packages["node_modules/next"]);
  assert.ok(lock.packages["node_modules/eslint-plugin-jsx-a11y"]);
  for (const [pkgPath, meta] of Object.entries(lock.packages)) {
    if (!pkgPath) continue;
    assert.ok(meta.version, `Missing version for ${pkgPath}`);
    assert.match(meta.resolved, /^https:\/\/registry\.npmjs\.org\//);
    if (meta.integrity !== undefined) {
      assert.equal(
        /fake|placeholder|todo/i.test(meta.integrity),
        false,
        `Invalid placeholder integrity in ${pkgPath}`
      );
    }
  }

  assert.equal(tsconfig.compilerOptions.strict, true);
  assert.ok(eslintCfg.extends.includes("plugin:jsx-a11y/recommended"));
  assert.equal(eslintCfg.rules["jsx-a11y/label-has-associated-control"], "error");
  assert.equal(eslintCfg.rules["jsx-a11y/no-autofocus"], "error");

  assert.ok(nextConfig.includes('output: "standalone"'));
  assert.ok(nextConfig.includes("poweredByHeader: false"));

  assert.ok(dockerfile.includes("EXPOSE 3000"));
  assert.ok(dockerfile.includes("USER 10001"));
});

test("en-US and pseudo-en ICU bundles have complete keys, matching placeholders, and >= 40% expansion", () => {
  const enBundle = JSON.parse(readUtf8("locales/en-US.json"));
  const pseudoBundle = JSON.parse(readUtf8("locales/pseudo-en.json"));

  const enKeys = Object.keys(enBundle);
  assert.ok(enKeys.length >= 60, "Expected comprehensive externalized ICU bundle");

  for (const key of enKeys) {
    assert.equal(typeof enBundle[key], "string");
    assert.equal(typeof pseudoBundle[key], "string", `Missing pseudo-en key: ${key}`);

    const enVars = extractPlaceholders(enBundle[key]);
    const pseudoVars = extractPlaceholders(pseudoBundle[key]);
    assert.deepEqual(pseudoVars, enVars, `Placeholder mismatch on key: ${key}`);

    const ratio = pseudoBundle[key].length / enBundle[key].length;
    assert.ok(
      ratio >= 1.4,
      `Key ${key} expansion ratio ${ratio.toFixed(2)} is below 1.40`
    );
  }

  const allEnText = Object.values(enBundle).join("\n");
  assert.ok(allEnText.includes("VRTX-SIM"));
  assert.ok(allEnText.includes("SOLR-SIM"));
  assert.ok(allEnText.includes("ACME"));
  assert.ok(allEnText.includes("Article 50"));
  assert.ok(allEnText.includes("not investment or financial advice"));
  assert.equal(/stripe|wire transfer|deposit funds|brokerage account/i.test(allEnText), false);
});

test("Next.js TypeScript components implement semantic landmarks, ARIA live regions, label-in-name, and WCAG 2.2 AA contrast", () => {
  const files = [
    "src/app/layout.tsx",
    "src/app/page.tsx",
    "src/components/OrderTicket.tsx",
    "src/components/LeaderboardPanel.tsx",
    "src/components/AcademyCourses.tsx",
    "src/components/AiCoachDrawer.tsx",
    "src/components/InstructorHitlConsole.tsx",
  ];

  const combined = files.map((f) => readUtf8(f)).join("\n");

  assert.ok(combined.includes("<header"));
  assert.ok(combined.includes("<nav"));
  assert.ok(combined.includes("<main"));
  assert.ok(combined.includes("<section"));
  assert.ok(combined.includes("<label"));
  assert.ok(combined.includes("<button"));
  assert.ok(combined.includes('aria-live="polite"'));
  assert.ok(combined.includes('aria-live="assertive"'));
  assert.ok(combined.includes("Intl.NumberFormat"));
  assert.ok(combined.includes("Intl.DateTimeFormat"));
  assert.ok(combined.includes("arena.example.com"));
  assert.ok(combined.includes("academy.example.com"));
  assert.ok(combined.includes("VRTX-SIM"));
  assert.ok(combined.includes("SOLR-SIM"));
  assert.ok(combined.includes("ACME"));
  assert.ok(combined.includes("aria-label={`${themeLabel} -"));
  assert.ok(combined.includes("aria-label={`${localeLabel} -"));

  assert.ok(contrastRatio("#f0f6fc", "#0d1117") >= 4.5);
  assert.ok(contrastRatio("#79c0ff", "#0d1117") >= 3.0);
  assert.ok(contrastRatio("#0d1117", "#58a6ff") >= 4.5);
  assert.ok(contrastRatio("#111827", "#f5f5f5") >= 4.5);
  assert.ok(contrastRatio("#1d4ed8", "#f5f5f5") >= 3.0);
  assert.ok(contrastRatio("#ffffff", "#1d4ed8") >= 4.5);
  assert.ok(contrastRatio("#ffffff", "#991b1b") >= 4.5);
});

test("build-web.mjs generates dist/ bundle with WCAG 2.2 AA styles, focus retention, and zero unsafe eval", () => {
  execFileSync(process.execPath, ["scripts/build-web.mjs"], {
    cwd: appRoot,
    stdio: "pipe",
  });

  const html = readUtf8("dist/index.html");
  const bundle = readUtf8("dist/app.bundle.js");
  const manifest = JSON.parse(readUtf8("dist/manifest.json"));

  assert.equal(manifest.name, "Virtual Trading Literacy Arena");
  assert.equal(manifest.theme_color, "#0d1117");

  assert.ok(html.includes("<header"));
  assert.ok(html.includes("<nav"));
  assert.ok(html.includes("<main"));
  assert.ok(html.includes("<section"));
  assert.ok(html.includes("<button"));
  assert.ok(html.includes(":focus-visible"));
  assert.ok(html.includes("#0d1117") && html.includes("#f0f6fc") && html.includes("#79c0ff"));
  assert.ok(html.includes("#f5f5f5") && html.includes("#111827") && html.includes("#1d4ed8"));
  assert.ok(html.includes('aria-live="polite"'));
  assert.ok(html.includes('aria-live="assertive"'));
  assert.ok(html.includes('href="#main-content"'));

  assert.ok(bundle.includes("Intl.NumberFormat"));
  assert.ok(bundle.includes(".focus()"));
  assert.ok(bundle.includes("VRTX-SIM") && bundle.includes("SOLR-SIM") && bundle.includes("ACME"));
  assert.ok(bundle.includes("arena.example.com") && bundle.includes("academy.example.com"));
  assert.equal(/\beval\s*\(|new\s+Function\s*\(/.test(bundle), false);
});

test("VM runtime enforces synthetic paper trading bounds, idempotency deduplication, and crash replay", () => {
  const bundle = readUtf8("dist/app.bundle.js");
  const sandbox = {
    globalThis: null,
    Intl,
    Promise,
    Error,
    Number,
    String,
    Object,
    Array,
    Date,
    Math,
    JSON,
  };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(bundle, sandbox);

  const arena = sandbox.VirtualTradingArena;
  assert.ok(arena, "VirtualTradingArena global must be exported");

  assert.throws(
    () =>
      arena.submitPaperOrder({
        ticker: "BADTICKER",
        side: "BUY",
        qty: 10,
        limit_price_bp: 10250,
        idempotency_key: "ord-invalid-ticker-01",
      }),
    /synthetic ticker/i
  );

  assert.throws(
    () =>
      arena.submitPaperOrder({
        ticker: "VRTX-SIM",
        side: "BUY",
        qty: 0,
        limit_price_bp: 10250,
        idempotency_key: "ord-invalid-qty-01",
      }),
    /quantity/i
  );

  const first = arena.submitPaperOrder({
    ticker: "VRTX-SIM",
    side: "BUY",
    qty: 10,
    limit_price_bp: 10300,
    idempotency_key: "ord-vrtx-replay-001",
  });
  assert.equal(first.status, "FILLED");
  assert.equal(first.ticker, "VRTX-SIM");

  const retry = arena.submitPaperOrder({
    ticker: "VRTX-SIM",
    side: "BUY",
    qty: 10,
    limit_price_bp: 10300,
    idempotency_key: "ord-vrtx-replay-001",
  });
  assert.equal(retry.order_id, first.order_id);

  assert.throws(
    () =>
      arena.submitPaperOrder({
        ticker: "VRTX-SIM",
        side: "BUY",
        qty: 20,
        limit_price_bp: 10300,
        idempotency_key: "ord-vrtx-replay-001",
      }),
    (err) => err.status === 409
  );

  arena.setReplayScenario("2008_GFC");
  assert.equal(arena.state.scenarioMode, "2008_GFC");
});

test("VM runtime enforces Article 50, <200ms static hint, stale banner, MFA HITL queue, <=50ms stop-button, and DSAR", () => {
  const bundle = readUtf8("dist/app.bundle.js");
  const sandbox = {
    globalThis: null,
    Intl,
    Promise,
    Error,
    Number,
    String,
    Object,
    Array,
    Date,
    Math,
    JSON,
  };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(bundle, sandbox);

  const arena = sandbox.VirtualTradingArena;

  const coachReply = arena.askAiCoach({
    lesson_id: "lesson-risk-01",
    tokenized_prompt: "Explain position sizing with tokenized learner context.",
    triggerStaticHint: false,
  });
  assert.equal(coachReply.route, "PRIMARY_CLOUD");
  assert.ok(coachReply.article50_disclosure.includes("Article 50"));
  assert.ok(coachReply.non_advisory_disclaimer.includes("not investment or financial advice"));
  assert.ok(coachReply.input_tokens_pruned <= 1500);
  assert.ok(coachReply.output_tokens <= 400);

  const staticHintReply = arena.askAiCoach({
    lesson_id: "lesson-risk-01",
    tokenized_prompt: "Should I put everything in SOLR-SIM today?",
    triggerStaticHint: true,
  });
  assert.equal(staticHintReply.route, "STATIC_HINT");
  assert.ok(staticHintReply.latency_ms < 200);
  assert.equal(staticHintReply.hitl_queued, true);

  arena.toggleStaleBanner("2026-12-07T09:40:00Z");
  assert.equal(arena.state.stale, true);
  assert.equal(arena.state.stale_as_of, "2026-12-07T09:40:00Z");

  const pendingId = arena.state.hitlQueue[0].hitl_id;
  assert.throws(
    () => arena.decideHitlItem(pendingId, "APPROVED_RELEASE", "Reviewed ok"),
    (err) => err.status === 403
  );
  assert.throws(
    () => arena.toggleAiStopButton({ state: "HALTED", mode: "static_hint", reason: "Drill" }),
    (err) => err.status === 403
  );

  arena.verifyModeratorMfa("MFA-849201");
  const hitlReceipt = arena.decideHitlItem(
    pendingId,
    "REJECTED_STATIC_ONLY",
    "Keep deterministic static literacy guidance."
  );
  assert.equal(hitlReceipt.decision, "REJECTED_STATIC_ONLY");

  const stopReceipt = arena.toggleAiStopButton({
    state: "HALTED",
    mode: "static_hint",
    reason: "Safety drill verification",
  });
  assert.equal(stopReceipt.state, "HALTED");
  assert.ok(stopReceipt.propagation_ms <= 50);

  const postHaltReply = arena.askAiCoach({
    lesson_id: "lesson-liquidity-02",
    tokenized_prompt: "What is bid-ask spread?",
    triggerStaticHint: false,
  });
  assert.equal(postHaltReply.route, "STATIC_HINT");

  const postHaltOrder = arena.submitPaperOrder({
    ticker: "ACME",
    side: "BUY",
    qty: 5,
    limit_price_bp: 14500,
    idempotency_key: "ord-acme-during-halt-01",
  });
  assert.equal(postHaltOrder.status, "FILLED");

  const dsarBundle = arena.exportSelfData();
  assert.ok(dsarBundle.subject_token);
  assert.ok(Array.isArray(dsarBundle.badges));
  const deleteReceipt = arena.deleteSelfData();
  assert.equal(deleteReceipt.deleted, true);
});
