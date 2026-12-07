import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const appRoot = path.resolve(__dirname, "..");
const distDir = path.join(appRoot, "dist");

const enUS = JSON.parse(
  fs.readFileSync(path.join(appRoot, "locales", "en-US.json"), "utf8")
);
const pseudoEn = JSON.parse(
  fs.readFileSync(path.join(appRoot, "locales", "pseudo-en.json"), "utf8")
);

fs.mkdirSync(distDir, { recursive: true });

const manifest = {
  name: "Virtual Trading Literacy Arena",
  short_name: "Trading Arena",
  description:
    "Accessible virtual paper trading on VRTX-SIM, SOLR-SIM, and ACME with AI literacy coaching and HITL safety console.",
  start_url: "/",
  scope: "/",
  display: "standalone",
  theme_color: "#0d1117",
  background_color: "#0d1117",
  icons: [],
};

const indexHtml = `<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="theme-color" content="#0d1117" />
  <title>Virtual Trading &amp; AI Financial-Literacy Arena</title>
  <link rel="manifest" href="./manifest.json" />
  <style>
    :root,
    [data-theme="dark"] {
      --bg: #0d1117;
      --fg: #f0f6fc;
      --fg-muted: #c9d1d9;
      --surface: #161b22;
      --surface-alt: #21262d;
      --border: #30363d;
      --accent: #58a6ff;
      --accent-fg: #0d1117;
      --positive: #3fb950;
      --negative: #ff7b72;
      --danger-bg: #991b1b;
      --danger-fg: #ffffff;
      --warn-bg: #2b2100;
      --warn-fg: #f0f6fc;
      --warn-border: #d29922;
      --focus-ring: #79c0ff;
    }

    [data-theme="light"] {
      --bg: #f5f5f5;
      --fg: #111827;
      --fg-muted: #374151;
      --surface: #ffffff;
      --surface-alt: #e5e7eb;
      --border: #6b7280;
      --accent: #1d4ed8;
      --accent-fg: #ffffff;
      --positive: #15803d;
      --negative: #b91c1c;
      --danger-bg: #991b1b;
      --danger-fg: #ffffff;
      --warn-bg: #fef3c7;
      --warn-fg: #111827;
      --warn-border: #b45309;
      --focus-ring: #1d4ed8;
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background-color: var(--bg);
      color: var(--fg);
      line-height: 1.5;
    }

    .skip-link {
      position: absolute;
      left: -9999px;
      top: 0;
      padding: 0.75rem 1rem;
      background: var(--accent);
      color: var(--accent-fg);
      font-weight: 700;
      z-index: 100;
      text-decoration: none;
      border-radius: 0.375rem;
    }

    .skip-link:focus {
      left: 1rem;
      top: 1rem;
      outline: 3px solid var(--focus-ring);
      outline-offset: 2px;
    }

    :focus-visible {
      outline: 3px solid var(--focus-ring);
      outline-offset: 2px;
    }

    .shell {
      max-width: 1120px;
      margin: 0 auto;
      padding: 1rem;
      display: grid;
      gap: 1rem;
    }

    .header-card,
    .panel,
    .notice-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 0.625rem;
      padding: 1rem;
    }

    .header-top {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
    }

    .subtitle {
      color: var(--fg-muted);
      margin: 0.25rem 0 0;
    }

    .toolbar,
    .nav-tabs,
    .form-row {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }

    button,
    input,
    select,
    textarea {
      font: inherit;
      min-height: 44px;
      min-width: 44px;
      border-radius: 0.5rem;
      border: 1px solid var(--border);
      padding: 0.5rem 0.875rem;
    }

    button {
      cursor: pointer;
      background: var(--surface-alt);
      color: var(--fg);
      font-weight: 600;
    }

    button[aria-selected="true"],
    button.primary {
      background: var(--accent);
      color: var(--accent-fg);
      border-color: var(--accent);
    }

    button.stop-btn {
      background: var(--danger-bg);
      color: var(--danger-fg);
      border-color: var(--danger-bg);
    }

    input,
    select,
    textarea {
      background: var(--bg);
      color: var(--fg);
    }

    .stale-banner {
      background: var(--warn-bg);
      color: var(--warn-fg);
      border: 2px solid var(--warn-border);
      border-radius: 0.625rem;
      padding: 0.875rem 1rem;
    }

    .assertive-banner {
      background: var(--danger-bg);
      color: var(--danger-fg);
      border-radius: 0.5rem;
      padding: 0.75rem 1rem;
      font-weight: 600;
    }

    .status-live {
      min-height: 1.5rem;
      color: var(--fg-muted);
    }

    .grid-list {
      display: grid;
      gap: 0.625rem;
      margin-top: 0.75rem;
    }

    .row-card {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      padding: 0.75rem;
      border: 1px solid var(--border);
      border-radius: 0.5rem;
      background: var(--surface-alt);
    }

    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 0.5rem;
    }

    th,
    td {
      text-align: left;
      padding: 0.625rem;
      border-bottom: 1px solid var(--border);
    }

    .pos { color: var(--positive); font-weight: 700; }
    .neg { color: var(--negative); font-weight: 700; }
  </style>
</head>
<body>
  <a class="skip-link" href="#main-content" id="skip-link">Skip to main workspace</a>
  <div class="shell">
    <header class="header-card">
      <div class="header-top">
        <div>
          <h1 id="app-title" style="margin:0;font-size:1.5rem;">Virtual Trading &amp; AI Financial-Literacy Arena</h1>
          <p id="app-subtitle" class="subtitle"></p>
          <p id="app-domain-badge" class="subtitle"></p>
        </div>
        <div class="toolbar">
          <button type="button" id="theme-toggle" aria-label="Dark - Switch color theme">Dark</button>
          <button type="button" id="locale-toggle" aria-label="en-US - Switch interface locale">en-US</button>
          <button type="button" id="stale-toggle">Simulate Stale Redis Cache</button>
        </div>
      </div>
    </header>

    <section id="stale-banner" class="stale-banner" role="status" aria-live="polite" hidden>
      <strong id="stale-title">Regional Redis cache fallback active</strong>
      <p id="stale-message" style="margin:0.25rem 0 0;"></p>
    </section>

    <nav id="primary-nav" aria-label="Arena primary navigation">
      <div class="nav-tabs" role="tablist" aria-label="Arena primary navigation">
        <button type="button" role="tab" id="tab-trading" aria-selected="true" data-tab="trading">Paper Trading</button>
        <button type="button" role="tab" id="tab-leaderboard" aria-selected="false" data-tab="leaderboard">Leaderboard</button>
        <button type="button" role="tab" id="tab-academy" aria-selected="false" data-tab="academy">Academy &amp; DSAR</button>
        <button type="button" role="tab" id="tab-coach" aria-selected="false" data-tab="coach">AI Coach</button>
        <button type="button" role="tab" id="tab-moderator" aria-selected="false" data-tab="moderator">Instructor HITL &amp; AI Stop</button>
      </div>
    </nav>

    <div id="status-live" class="status-live" role="status" aria-live="polite"></div>
    <div id="stop-assertive-live" class="assertive-banner" role="alert" aria-live="assertive" hidden></div>

    <main id="main-content" tabindex="-1" aria-label="Virtual trading and AI literacy arena workspace">
      <section class="panel" id="panel-view"></section>
    </main>
  </div>
  <script src="./app.bundle.js" defer></script>
</body>
</html>
`;

const bundleJs = `(function () {
  "use strict";

  var LOCALES = ${JSON.stringify({ "en-US": enUS, "pseudo-en": pseudoEn }, null, 2)};
  var ALLOWED_TICKERS = ["VRTX-SIM", "SOLR-SIM", "ACME"];
  var ARENA_ORIGIN = "https://arena.example.com";
  var ACADEMY_ORIGIN = "https://academy.example.com";

  var state = {
    theme: "dark",
    locale: "en-US",
    activeTab: "trading",
    scenarioMode: "LIVE_SIM",
    stale: false,
    stale_as_of: null,
    virtualCashBp: 10000000,
    positions: [
      { ticker: "VRTX-SIM", qty: 25, avgCostBp: 10200, lastPriceBp: 10245 },
      { ticker: "SOLR-SIM", qty: 40, avgCostBp: 5380, lastPriceBp: 5420 },
      { ticker: "ACME", qty: 15, avgCostBp: 14400, lastPriceBp: 14685 }
    ],
    orders: [
      {
        order_id: "ord-seed-001",
        idempotency_key: "seed-vrtx-001",
        ticker: "VRTX-SIM",
        side: "BUY",
        qty: 25,
        limit_price_bp: 10200,
        status: "FILLED",
        version: 1
      }
    ],
    idempotencyIndex: {},
    cohort: "cohort-2026-fall",
    leaderboard: [
      { rank: 1, opaque_learner_token: "tok_cohort_88a1", pnl_bp: 642 },
      { rank: 2, opaque_learner_token: "ret_learner_04f2", pnl_bp: 518 },
      { rank: 3, opaque_learner_token: "tok_cohort_19c4", pnl_bp: 415 }
    ],
    badges: ["Risk Guardrail Starter"],
    completedCourses: ["course-risk-01"],
    lastCoachReply: null,
    mfaVerified: false,
    stopState: "ACTIVE",
    stopMode: "static_hint",
    stopPropagationMs: 18,
    hitlQueue: [
      {
        hitl_id: "hitl-20261207-01",
        opaque_token: "tok_cohort_88a1",
        flag_reason: "MODEL_ARMOR_NON_ADVISORY_ESCALATION",
        redacted_snippet: "Asked for guaranteed return price target on VRTX-SIM.",
        status: "PENDING",
        version: 1
      }
    ],
    statusMessage: ""
  };

  function resolveIntlLocale(locale) {
    return locale === "pseudo-en" ? "en-US" : locale;
  }

  function t(key, params) {
    var bundle = LOCALES[state.locale] || LOCALES["en-US"];
    var template = bundle[key] || LOCALES["en-US"][key] || key;
    var values = params || {};
    return template.replace(/\\{([a-zA-Z0-9_]+)\\}/g, function (_, name) {
      return Object.prototype.hasOwnProperty.call(values, name)
        ? String(values[name])
        : "{" + name + "}";
    });
  }

  function formatCurrencyBp(bp) {
    return new Intl.NumberFormat(resolveIntlLocale(state.locale), {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(bp / 100);
  }

  function formatPercentBp(bp) {
    return new Intl.NumberFormat(resolveIntlLocale(state.locale), {
      style: "percent",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      signDisplay: "exceptZero"
    }).format(bp / 10000);
  }

  function formatInteger(val) {
    return new Intl.NumberFormat(resolveIntlLocale(state.locale), {
      maximumFractionDigits: 0
    }).format(val);
  }

  function formatUtcTimestamp(isoString) {
    var date = new Date(isoString);
    if (Number.isNaN(date.getTime())) {
      return isoString;
    }
    return (
      new Intl.DateTimeFormat(resolveIntlLocale(state.locale), {
        year: "numeric",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
        timeZone: "UTC"
      }).format(date) + " UTC"
    );
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setReplayScenario(mode) {
    state.scenarioMode = String(mode || "LIVE_SIM");
    render();
    return state.scenarioMode;
  }

  function submitPaperOrder(input) {
    var req = input || {};
    var ticker = String(req.ticker || "").trim().toUpperCase();
    if (ALLOWED_TICKERS.indexOf(ticker) === -1) {
      var tickerErr = new Error(t("errors.invalidTicker"));
      tickerErr.status = 400;
      throw tickerErr;
    }
    var side = req.side === "SELL" ? "SELL" : "BUY";
    var qty = Number(req.qty);
    if (!Number.isInteger(qty) || qty < 1 || qty > 100000) {
      var qtyErr = new Error(t("errors.invalidQty"));
      qtyErr.status = 400;
      throw qtyErr;
    }
    var limitPriceBp = Number(req.limit_price_bp);
    if (!Number.isInteger(limitPriceBp) || limitPriceBp < 1) {
      var priceErr = new Error(t("errors.invalidPrice"));
      priceErr.status = 400;
      throw priceErr;
    }
    var idemKey = String(req.idempotency_key || ("ord-" + (state.orders.length + 1))).trim();
    var existing = state.idempotencyIndex[idemKey];
    if (existing) {
      var matches =
        existing.ticker === ticker &&
        existing.side === side &&
        existing.qty === qty &&
        existing.limit_price_bp === limitPriceBp;
      if (!matches) {
        var conflictErr = new Error(t("errors.idempotencyConflict"));
        conflictErr.status = 409;
        throw conflictErr;
      }
      state.statusMessage = t("trading.orderAccepted", {
        orderId: existing.order_id,
        ticker: existing.ticker,
        side: existing.side,
        qty: existing.qty,
        latencyMs: 28
      });
      render();
      return existing;
    }

    var order = {
      order_id: "ord-sim-" + (state.orders.length + 1),
      idempotency_key: idemKey,
      ticker: ticker,
      side: side,
      qty: qty,
      limit_price_bp: limitPriceBp,
      status: "FILLED",
      version: 1,
      ts_utc: "2026-12-07T09:45:00Z"
    };
    state.idempotencyIndex[idemKey] = order;
    state.orders.unshift(order);

    if (side === "BUY") {
      state.virtualCashBp = Math.max(0, state.virtualCashBp - qty * limitPriceBp);
    } else {
      state.virtualCashBp += qty * limitPriceBp;
    }

    state.positions = state.positions.map(function (pos) {
      if (pos.ticker !== ticker) return pos;
      return {
        ticker: pos.ticker,
        qty: side === "BUY" ? pos.qty + qty : Math.max(0, pos.qty - qty),
        avgCostBp: pos.avgCostBp,
        lastPriceBp: pos.lastPriceBp
      };
    });

    state.statusMessage = t("trading.orderAccepted", {
      orderId: order.order_id,
      ticker: order.ticker,
      side: order.side,
      qty: order.qty,
      latencyMs: 31
    });
    render();
    return order;
  }

  function cancelPaperOrder(orderId) {
    state.orders = state.orders.map(function (ord) {
      if (ord.order_id !== orderId) return ord;
      return {
        order_id: ord.order_id,
        idempotency_key: ord.idempotency_key,
        ticker: ord.ticker,
        side: ord.side,
        qty: ord.qty,
        limit_price_bp: ord.limit_price_bp,
        status: "CANCELLED",
        version: ord.version + 1,
        ts_utc: ord.ts_utc
      };
    });
    state.statusMessage = t("trading.orderCancelled", { orderId: orderId });
    render();
  }

  function toggleStaleBanner(isoTimestamp) {
    if (isoTimestamp) {
      state.stale = true;
      state.stale_as_of = isoTimestamp;
    } else {
      state.stale = false;
      state.stale_as_of = null;
    }
    render();
    return state.stale_as_of;
  }

  function askAiCoach(input) {
    var req = input || {};
    var prompt = String(req.tokenized_prompt || "").trim();
    if (!prompt) {
      var err = new Error(t("errors.emptyPrompt"));
      err.status = 400;
      throw err;
    }
    var triggerStatic = Boolean(req.triggerStaticHint) || state.stopState === "HALTED";
    var approxTokens = Math.min(1500, Math.max(8, prompt.split(/\\s+/).length * 2));
    var route = triggerStatic ? "STATIC_HINT" : "PRIMARY_CLOUD";
    var hitlQueued = Boolean(req.triggerStaticHint);

    if (hitlQueued) {
      state.hitlQueue.unshift({
        hitl_id: "hitl-20261207-" + (state.hitlQueue.length + 1),
        opaque_token: "tok_cohort_88a1",
        flag_reason: "MODEL_ARMOR_NON_ADVISORY_FLAG",
        redacted_snippet: "Flagged tokenized query queued for instructor approval.",
        status: "PENDING",
        version: 1
      });
    }

    var reply = {
      answer: triggerStatic
        ? "Static Educational Hint: Review limit-price protection and diversification principles in " + ACADEMY_ORIGIN + "."
        : "Educational Overview: Limit prices bound simulated fills on " + ARENA_ORIGIN + " without guaranteeing immediate execution.",
      route: route,
      article50_disclosure: t("coach.art50Title"),
      non_advisory_disclaimer: t("coach.art50Body"),
      hitl_queued: hitlQueued,
      input_tokens_pruned: approxTokens,
      output_tokens: triggerStatic ? 28 : 118,
      latency_ms: triggerStatic ? 45 : 390
    };
    state.lastCoachReply = reply;
    render();
    return reply;
  }

  function verifyModeratorMfa(code) {
    if (!String(code || "").trim()) {
      var err = new Error(t("hitl.mfaRequiredError"));
      err.status = 401;
      throw err;
    }
    state.mfaVerified = true;
    state.statusMessage = t("hitl.mfaVerifiedStatus");
    render();
    return true;
  }

  function decideHitlItem(hitlId, decision, rationale) {
    if (!state.mfaVerified) {
      var authErr = new Error(t("hitl.mfaRequiredError"));
      authErr.status = 403;
      throw authErr;
    }
    if (!String(rationale || "").trim()) {
      var ratErr = new Error(t("errors.emptyRationale"));
      ratErr.status = 400;
      throw ratErr;
    }
    var updated = null;
    state.hitlQueue = state.hitlQueue.map(function (item) {
      if (item.hitl_id !== hitlId) return item;
      updated = {
        hitl_id: item.hitl_id,
        opaque_token: item.opaque_token,
        flag_reason: item.flag_reason,
        redacted_snippet: item.redacted_snippet,
        status: decision,
        version: item.version + 1
      };
      return updated;
    });
    if (!updated) {
      var notFoundErr = new Error("HITL item not found");
      notFoundErr.status = 404;
      throw notFoundErr;
    }
    state.statusMessage = t("hitl.decisionApplied", {
      hitlId: hitlId,
      decision: decision,
      version: updated.version
    });
    render();
    return {
      hitl_id: hitlId,
      decision: decision,
      version: updated.version,
      audit_id: "aud-20261207-hitl-" + updated.version,
      ts_utc: "2026-12-07T09:50:00Z"
    };
  }

  function toggleAiStopButton(input) {
    if (!state.mfaVerified) {
      var authErr = new Error(t("hitl.mfaRequiredError"));
      authErr.status = 403;
      throw authErr;
    }
    var req = input || {};
    var reason = String(req.reason || "").trim();
    if (!reason) {
      var err = new Error(t("errors.emptyRationale"));
      err.status = 400;
      throw err;
    }
    state.stopState = req.state === "HALTED" ? "HALTED" : "ACTIVE";
    state.stopMode = req.mode === "local_vllm" ? "local_vllm" : "static_hint";
    state.stopPropagationMs = 22;
    state.statusMessage = t("hitl.stopAssertiveNotice", {
      state: state.stopState === "HALTED" ? t("hitl.stopHalted") : t("hitl.stopActive"),
      mode: state.stopMode,
      latencyMs: state.stopPropagationMs
    });
    render();
    return {
      state: state.stopState,
      mode: state.stopMode,
      propagation_ms: state.stopPropagationMs,
      audit_id: "aud-20261207-stop-1",
      ts_utc: "2026-12-07T09:51:00Z"
    };
  }

  function exportSelfData() {
    var bundle = {
      subject_token: "tok_cohort_88a1",
      exported_utc: "2026-12-07T09:52:00Z",
      portfolio: {
        portfolio_id: "pf-tok_cohort_88a1",
        virtual_cash_bp: state.virtualCashBp,
        positions: state.positions,
        stale: state.stale,
        stale_as_of: state.stale_as_of
      },
      completed_courses: state.completedCourses.slice(),
      badges: state.badges.slice()
    };
    state.statusMessage = t("academy.dsarExported", { token: bundle.subject_token });
    render();
    return bundle;
  }

  function deleteSelfData() {
    state.orders = [];
    state.positions = [];
    state.badges = [];
    state.completedCourses = [];
    state.statusMessage = t("academy.dsarDeleted", { token: "tok_cohort_88a1" });
    render();
    return {
      subject_token: "tok_cohort_88a1",
      deleted: true,
      deleted_utc: "2026-12-07T09:53:00Z"
    };
  }

  function renderChrome() {
    document.documentElement.setAttribute("data-theme", state.theme);
    var titleEl = document.getElementById("app-title");
    var subEl = document.getElementById("app-subtitle");
    var badgeEl = document.getElementById("app-domain-badge");
    var themeBtn = document.getElementById("theme-toggle");
    var localeBtn = document.getElementById("locale-toggle");
    var staleBtn = document.getElementById("stale-toggle");
    var staleBanner = document.getElementById("stale-banner");
    var staleTitle = document.getElementById("stale-title");
    var staleMessage = document.getElementById("stale-message");
    var statusLive = document.getElementById("status-live");
    var assertiveLive = document.getElementById("stop-assertive-live");

    if (titleEl) titleEl.textContent = t("app.title");
    if (subEl) subEl.textContent = t("app.subtitle");
    if (badgeEl) badgeEl.textContent = t("app.domainBadge") + " | " + t("app.simulationDisclaimer");

    if (themeBtn) {
      var themeLabel = t(state.theme === "dark" ? "theme.dark" : "theme.light");
      themeBtn.textContent = themeLabel;
      themeBtn.setAttribute("aria-label", themeLabel + " - " + t("theme.toggleLabel"));
    }
    if (localeBtn) {
      var localeLabel = t(state.locale === "en-US" ? "locale.enUS" : "locale.pseudoEn");
      localeBtn.textContent = localeLabel;
      localeBtn.setAttribute("aria-label", localeLabel + " - " + t("locale.toggleLabel"));
    }
    if (staleBtn) {
      staleBtn.textContent = state.stale ? t("stale.toggleClear") : t("stale.toggleEnable");
    }

    var tabs = document.querySelectorAll("[role='tab']");
    tabs.forEach(function (tabEl) {
      var id = tabEl.getAttribute("data-tab");
      tabEl.setAttribute("aria-selected", state.activeTab === id ? "true" : "false");
      tabEl.textContent = t("nav." + id);
    });

    if (staleBanner && staleTitle && staleMessage) {
      if (state.stale && state.stale_as_of) {
        staleBanner.hidden = false;
        staleTitle.textContent = t("stale.bannerTitle");
        staleMessage.textContent = t("stale.bannerMessage", {
          timestamp: formatUtcTimestamp(state.stale_as_of)
        });
      } else {
        staleBanner.hidden = true;
      }
    }

    if (statusLive) statusLive.textContent = state.statusMessage;

    if (assertiveLive) {
      if (state.stopState === "HALTED") {
        assertiveLive.hidden = false;
        assertiveLive.textContent = t("hitl.stopAssertiveNotice", {
          state: t("hitl.stopHalted"),
          mode: state.stopMode,
          latencyMs: state.stopPropagationMs
        });
      } else {
        assertiveLive.hidden = true;
      }
    }
  }

  function renderView() {
    var panel = document.getElementById("panel-view");
    if (!panel) return;

    if (state.activeTab === "trading") {
      var posRows = state.positions
        .map(function (p) {
          return "<tr><td>" + escapeHtml(p.ticker) + "</td><td>" + escapeHtml(formatInteger(p.qty)) +
            "</td><td>" + escapeHtml(formatCurrencyBp(p.avgCostBp)) + "</td><td>" +
            escapeHtml(formatCurrencyBp(p.lastPriceBp)) + "</td></tr>";
        })
        .join("");
      var ordRows = state.orders
        .map(function (o) {
          var cancelBtn = o.status !== "CANCELLED"
            ? '<button type="button" data-cancel-order="' + escapeHtml(o.order_id) + '">' + escapeHtml(t("trading.cancelButton")) + "</button>"
            : "";
          return "<tr><td>" + escapeHtml(o.order_id) + "</td><td>" + escapeHtml(o.ticker) +
            "</td><td>" + escapeHtml(o.side) + "</td><td>" + escapeHtml(formatInteger(o.qty)) +
            "</td><td>" + escapeHtml(o.status) + " " + cancelBtn + "</td></tr>";
        })
        .join("");

      panel.innerHTML =
        '<h2 id="panel-heading" tabindex="-1">' + escapeHtml(t("trading.heading")) + "</h2>" +
        "<p>" + escapeHtml(t("trading.virtualCashLabel", { cash: formatCurrencyBp(state.virtualCashBp) })) + "</p>" +
        '<div class="form-row"><label for="scenario-select">' + escapeHtml(t("trading.scenarioLabel")) + "</label>" +
        '<select id="scenario-select">' +
        '<option value="LIVE_SIM"' + (state.scenarioMode === "LIVE_SIM" ? " selected" : "") + ">" + escapeHtml(t("trading.scenarioLive")) + "</option>" +
        '<option value="1987_CRASH"' + (state.scenarioMode === "1987_CRASH" ? " selected" : "") + ">" + escapeHtml(t("trading.scenario1987")) + "</option>" +
        '<option value="2008_GFC"' + (state.scenarioMode === "2008_GFC" ? " selected" : "") + ">" + escapeHtml(t("trading.scenario2008")) + "</option>" +
        '<option value="2020_VOL"' + (state.scenarioMode === "2020_VOL" ? " selected" : "") + ">" + escapeHtml(t("trading.scenario2020")) + "</option>" +
        "</select></div>" +
        '<div class="form-row"><label for="order-ticker">' + escapeHtml(t("trading.tickerLabel")) + "</label>" +
        '<select id="order-ticker"><option value="VRTX-SIM">VRTX-SIM</option><option value="SOLR-SIM">SOLR-SIM</option><option value="ACME">ACME</option></select>' +
        '<label for="order-side">' + escapeHtml(t("trading.sideLabel")) + "</label>" +
        '<select id="order-side"><option value="BUY">' + escapeHtml(t("trading.sideBuy")) + '</option><option value="SELL">' + escapeHtml(t("trading.sideSell")) + "</option></select>" +
        '<label for="order-qty">' + escapeHtml(t("trading.qtyLabel")) + "</label>" +
        '<input id="order-qty" type="number" min="1" max="100000" value="10" />' +
        '<label for="order-price">' + escapeHtml(t("trading.limitPriceLabel")) + "</label>" +
        '<input id="order-price" type="number" min="1" value="10250" />' +
        '<button type="button" class="primary" id="submit-order-btn">' + escapeHtml(t("trading.submitButton")) + "</button></div>" +
        "<h3>" + escapeHtml(t("trading.positionsHeading")) + "</h3>" +
        "<table><thead><tr><th>" + escapeHtml(t("trading.colTicker")) + "</th><th>" + escapeHtml(t("trading.colQty")) + "</th><th>" + escapeHtml(t("trading.colAvgCost")) + "</th><th>" + escapeHtml(t("trading.colLastPrice")) + "</th></tr></thead><tbody>" + posRows + "</tbody></table>" +
        "<h3>" + escapeHtml(t("trading.fillsHeading")) + "</h3>" +
        "<table><thead><tr><th>" + escapeHtml(t("trading.colOrderId")) + "</th><th>" + escapeHtml(t("trading.colTicker")) + "</th><th>" + escapeHtml(t("trading.sideLabel")) + "</th><th>" + escapeHtml(t("trading.colQty")) + "</th><th>" + escapeHtml(t("trading.colStatus")) + "</th></tr></thead><tbody>" + ordRows + "</tbody></table>";
      return;
    }

    if (state.activeTab === "leaderboard") {
      var lbRows = state.leaderboard
        .map(function (row) {
          var cls = row.pnl_bp >= 0 ? "pos" : "neg";
          return "<tr><td>" + escapeHtml(formatInteger(row.rank)) + "</td><td>" + escapeHtml(row.opaque_learner_token) + '</td><td class="' + cls + '">' + escapeHtml(formatPercentBp(row.pnl_bp)) + "</td></tr>";
        })
        .join("");
      panel.innerHTML =
        '<h2 id="panel-heading" tabindex="-1">' + escapeHtml(t("leaderboard.heading")) + "</h2>" +
        '<div class="form-row"><button type="button" class="primary" id="refresh-lb-btn">' + escapeHtml(t("leaderboard.refreshButton")) + "</button></div>" +
        "<table><thead><tr><th>" + escapeHtml(t("leaderboard.colRank")) + "</th><th>" + escapeHtml(t("leaderboard.colLearner")) + "</th><th>" + escapeHtml(t("leaderboard.colPnl")) + "</th></tr></thead><tbody>" + lbRows + "</tbody></table>";
      return;
    }

    if (state.activeTab === "academy") {
      var badgeHtml = state.badges.map(function (b) { return "<li>" + escapeHtml(b) + "</li>"; }).join("");
      panel.innerHTML =
        '<h2 id="panel-heading" tabindex="-1">' + escapeHtml(t("academy.heading")) + "</h2>" +
        "<p>" + escapeHtml(t("academy.domainInfo")) + "</p>" +
        "<h3>" + escapeHtml(t("academy.badgesHeading")) + "</h3><ul>" + badgeHtml + "</ul>" +
        "<h3>" + escapeHtml(t("academy.dsarHeading")) + "</h3>" +
        '<div class="form-row"><button type="button" class="primary" id="dsar-export-btn">' + escapeHtml(t("academy.dsarExport")) + "</button>" +
        '<button type="button" class="stop-btn" id="dsar-delete-btn">' + escapeHtml(t("academy.dsarDelete")) + "</button></div>";
      return;
    }

    if (state.activeTab === "coach") {
      var replyHtml = "";
      if (state.lastCoachReply) {
        var r = state.lastCoachReply;
        replyHtml =
          '<div class="notice-card" role="status" aria-live="polite">' +
          (r.route === "STATIC_HINT"
            ? "<strong>" + escapeHtml(t("coach.staticHintTitle")) + "</strong><p>" +
              escapeHtml(t("coach.staticHintBanner", { latencyMs: r.latency_ms, reason: r.hitl_queued ? "HITL_QUEUED" : "STOP_OR_FALLBACK" })) + "</p>"
            : "") +
          "<p>" + escapeHtml(t("coach.routeLabel", { route: r.route, inTokens: r.input_tokens_pruned, outTokens: r.output_tokens })) + "</p>" +
          "<p>" + escapeHtml(r.answer) + "</p></div>";
      }
      panel.innerHTML =
        '<h2 id="panel-heading" tabindex="-1">' + escapeHtml(t("coach.heading")) + "</h2>" +
        '<div class="notice-card" role="region" aria-live="polite"><strong>' + escapeHtml(t("coach.art50Title")) + "</strong><p>" + escapeHtml(t("coach.art50Body")) + "</p><p>" + escapeHtml(t("coach.piiNotice")) + "</p></div>" +
        '<div class="grid-list"><label for="coach-prompt">' + escapeHtml(t("coach.promptLabel")) + "</label>" +
        '<textarea id="coach-prompt" rows="3">Explain limit order slippage protection for VRTX-SIM.</textarea>' +
        '<div class="form-row"><button type="button" class="primary" id="coach-ask-btn">' + escapeHtml(t("coach.askButton")) + "</button>" +
        '<button type="button" id="coach-static-btn">' + escapeHtml(t("coach.staticTriggerButton")) + "</button></div></div>" +
        replyHtml;
      return;
    }

    if (state.activeTab === "moderator") {
      var queueHtml = state.hitlQueue
        .map(function (item) {
          return '<div class="row-card"><div><strong>' + escapeHtml(item.hitl_id) + "</strong> (" + escapeHtml(item.opaque_token) + ") - " +
            escapeHtml(item.status) + "<p>" + escapeHtml(item.redacted_snippet) + "</p></div>" +
            '<div class="form-row"><button type="button" data-hitl-approve="' + escapeHtml(item.hitl_id) + '">' + escapeHtml(t("hitl.approveButton")) + "</button>" +
            '<button type="button" data-hitl-reject="' + escapeHtml(item.hitl_id) + '">' + escapeHtml(t("hitl.rejectButton")) + "</button></div></div>";
        })
        .join("");
      panel.innerHTML =
        '<h2 id="panel-heading" tabindex="-1">' + escapeHtml(t("hitl.heading")) + "</h2>" +
        '<div class="form-row"><label for="mfa-input">' + escapeHtml(t("hitl.mfaLabel")) + "</label>" +
        '<input id="mfa-input" type="text" value="849201" />' +
        '<button type="button" class="primary" id="mfa-verify-btn">' + escapeHtml(t("hitl.mfaVerifyButton")) + "</button></div>" +
        '<div class="form-row"><label for="stop-reason">' + escapeHtml(t("hitl.stopReasonLabel")) + "</label>" +
        '<input id="stop-reason" type="text" value="Safety drill verification" />' +
        '<button type="button" class="stop-btn" id="ai-stop-btn">' +
        escapeHtml(state.stopState === "ACTIVE" ? t("hitl.stopHaltButton") : t("hitl.stopResumeButton")) + "</button></div>" +
        '<div class="grid-list"><label for="hitl-rationale">' + escapeHtml(t("hitl.rationaleLabel")) + "</label>" +
        '<input id="hitl-rationale" type="text" value="Verified static educational hint compliance." />' +
        queueHtml + "</div>";
    }
  }

  function render() {
    if (typeof document === "undefined") {
      return;
    }
    renderChrome();
    renderView();
  }

  function restoreFocusById(id) {
    if (typeof document === "undefined") return;
    var el = document.getElementById(id);
    if (el) el.focus();
  }

  function wireEvents() {
    var themeBtn = document.getElementById("theme-toggle");
    var localeBtn = document.getElementById("locale-toggle");
    var staleBtn = document.getElementById("stale-toggle");
    var panel = document.getElementById("panel-view");
    var tabList = document.querySelector("[role='tablist']");

    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        state.theme = state.theme === "dark" ? "light" : "dark";
        render();
        restoreFocusById("theme-toggle");
      });
    }
    if (localeBtn) {
      localeBtn.addEventListener("click", function () {
        state.locale = state.locale === "en-US" ? "pseudo-en" : "en-US";
        render();
        restoreFocusById("locale-toggle");
      });
    }
    if (staleBtn) {
      staleBtn.addEventListener("click", function () {
        toggleStaleBanner(state.stale ? null : "2026-12-07T09:40:00Z");
        restoreFocusById("stale-toggle");
      });
    }
    if (tabList) {
      var tabs = Array.prototype.slice.call(tabList.querySelectorAll("[role='tab']"));
      tabs.forEach(function (tab, idx) {
        tab.addEventListener("click", function () {
          state.activeTab = tab.getAttribute("data-tab") || "trading";
          render();
          tab.focus();
        });
        tab.addEventListener("keydown", function (event) {
          var nextIdx = idx;
          if (event.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
          else if (event.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
          else if (event.key === "Home") nextIdx = 0;
          else if (event.key === "End") nextIdx = tabs.length - 1;
          else return;
          event.preventDefault();
          var target = tabs[nextIdx];
          state.activeTab = target.getAttribute("data-tab") || "trading";
          render();
          target.focus();
        });
      });
    }

    if (panel) {
      panel.addEventListener("change", function (event) {
        if (event.target && event.target.id === "scenario-select") {
          setReplayScenario(event.target.value);
          restoreFocusById("scenario-select");
        }
      });

      panel.addEventListener("click", function (event) {
        var target = event.target.closest("button");
        if (!target) return;
        try {
          if (target.id === "submit-order-btn") {
            var tk = document.getElementById("order-ticker");
            var sd = document.getElementById("order-side");
            var q = document.getElementById("order-qty");
            var pr = document.getElementById("order-price");
            submitPaperOrder({
              ticker: tk ? tk.value : "VRTX-SIM",
              side: sd ? sd.value : "BUY",
              qty: Number.parseInt(q ? q.value : "10", 10),
              limit_price_bp: Number.parseInt(pr ? pr.value : "10250", 10),
              idempotency_key: "ui-" + Date.now()
            });
            restoreFocusById("submit-order-btn");
            return;
          }
          var cancelOrderId = target.getAttribute("data-cancel-order");
          if (cancelOrderId) {
            cancelPaperOrder(cancelOrderId);
            restoreFocusById("panel-heading");
            return;
          }
          if (target.id === "refresh-lb-btn") {
            state.statusMessage = t("leaderboard.refreshed", { cohort: state.cohort, count: state.leaderboard.length });
            render();
            restoreFocusById("refresh-lb-btn");
            return;
          }
          if (target.id === "dsar-export-btn") {
            exportSelfData();
            restoreFocusById("dsar-export-btn");
            return;
          }
          if (target.id === "dsar-delete-btn") {
            deleteSelfData();
            restoreFocusById("dsar-delete-btn");
            return;
          }
          if (target.id === "coach-ask-btn" || target.id === "coach-static-btn") {
            var promptEl = document.getElementById("coach-prompt");
            askAiCoach({
              lesson_id: "lesson-risk-01",
              tokenized_prompt: promptEl ? promptEl.value : "",
              triggerStaticHint: target.id === "coach-static-btn"
            });
            restoreFocusById(target.id);
            return;
          }
          if (target.id === "mfa-verify-btn") {
            var mfaEl = document.getElementById("mfa-input");
            verifyModeratorMfa(mfaEl ? mfaEl.value : "");
            restoreFocusById("mfa-verify-btn");
            return;
          }
          if (target.id === "ai-stop-btn") {
            var reasonEl = document.getElementById("stop-reason");
            toggleAiStopButton({
              state: state.stopState === "ACTIVE" ? "HALTED" : "ACTIVE",
              mode: "static_hint",
              reason: reasonEl ? reasonEl.value : "Safety drill"
            });
            restoreFocusById("ai-stop-btn");
            return;
          }
          var approveId = target.getAttribute("data-hitl-approve");
          if (approveId) {
            var ratA = document.getElementById("hitl-rationale");
            decideHitlItem(approveId, "APPROVED_RELEASE", ratA ? ratA.value : "Approved");
            restoreFocusById("panel-heading");
            return;
          }
          var rejectId = target.getAttribute("data-hitl-reject");
          if (rejectId) {
            var ratR = document.getElementById("hitl-rationale");
            decideHitlItem(rejectId, "REJECTED_STATIC_ONLY", ratR ? ratR.value : "Rejected");
            restoreFocusById("panel-heading");
          }
        } catch (err) {
          state.statusMessage = err && err.message ? err.message : "Operation rejected";
          render();
        }
      });
    }
  }

  function init() {
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", function () {
          render();
          wireEvents();
        });
      } else {
        render();
        wireEvents();
      }
    }
  }

  globalThis.VirtualTradingArena = {
    state: state,
    t: t,
    formatCurrencyBp: formatCurrencyBp,
    formatPercentBp: formatPercentBp,
    formatInteger: formatInteger,
    formatUtcTimestamp: formatUtcTimestamp,
    setReplayScenario: setReplayScenario,
    submitPaperOrder: submitPaperOrder,
    cancelPaperOrder: cancelPaperOrder,
    toggleStaleBanner: toggleStaleBanner,
    askAiCoach: askAiCoach,
    verifyModeratorMfa: verifyModeratorMfa,
    decideHitlItem: decideHitlItem,
    toggleAiStopButton: toggleAiStopButton,
    exportSelfData: exportSelfData,
    deleteSelfData: deleteSelfData,
    render: render
  };

  init();
})();
`;

fs.writeFileSync(
  path.join(distDir, "manifest.json"),
  JSON.stringify(manifest, null, 2) + "\n",
  "utf8"
);
fs.writeFileSync(path.join(distDir, "index.html"), indexHtml, "utf8");
fs.writeFileSync(path.join(distDir, "app.bundle.js"), bundleJs, "utf8");
console.log("Built dist/manifest.json, dist/index.html, and dist/app.bundle.js");
