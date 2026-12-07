"use client";

import React, { useCallback, useMemo, useState } from "react";
import enUS from "../../locales/en-US.json";
import pseudoEn from "../../locales/pseudo-en.json";
import { AcademyCourses } from "../components/AcademyCourses";
import { AiCoachDrawer, type CoachReply } from "../components/AiCoachDrawer";
import {
  InstructorHitlConsole,
  type HitlItem,
  type StopMode,
  type StopState,
} from "../components/InstructorHitlConsole";
import { LeaderboardPanel, type LeaderboardEntry } from "../components/LeaderboardPanel";
import { OrderTicket, type PaperOrder, type PositionItem } from "../components/OrderTicket";

type LocaleKey = "en-US" | "pseudo-en";
type ThemeKey = "dark" | "light";
type TabKey = "trading" | "leaderboard" | "academy" | "coach" | "moderator";

const BUNDLES: Record<LocaleKey, Record<string, string>> = {
  "en-US": enUS,
  "pseudo-en": pseudoEn,
};

export default function ArenaPage() {
  const [theme, setTheme] = useState<ThemeKey>("dark");
  const [locale, setLocale] = useState<LocaleKey>("en-US");
  const [activeTab, setActiveTab] = useState<TabKey>("trading");
  const [staleAsOf, setStaleAsOf] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("");

  const [scenarioMode, setScenarioMode] = useState<string>("LIVE_SIM");
  const [virtualCashBp, setVirtualCashBp] = useState<number>(10000000);
  const [positions, setPositions] = useState<PositionItem[]>([
    { ticker: "VRTX-SIM", qty: 25, avgCostBp: 10200, lastPriceBp: 10245 },
    { ticker: "SOLR-SIM", qty: 40, avgCostBp: 5380, lastPriceBp: 5420 },
    { ticker: "ACME", qty: 15, avgCostBp: 14400, lastPriceBp: 14685 },
  ]);
  const [orders, setOrders] = useState<PaperOrder[]>([
    {
      orderId: "ord-seed-001",
      idempotencyKey: "seed-vrtx-001",
      ticker: "VRTX-SIM",
      side: "BUY",
      qty: 25,
      limitPriceBp: 10200,
      status: "FILLED",
      version: 1,
    },
  ]);

  const [cohort, setCohort] = useState<string>("cohort-2026-fall");
  const [leaderboard] = useState<LeaderboardEntry[]>([
    { rank: 1, opaqueLearnerToken: "tok_cohort_88a1", pnlBp: 642 },
    { rank: 2, opaqueLearnerToken: "ret_learner_04f2", pnlBp: 518 },
    { rank: 3, opaqueLearnerToken: "tok_cohort_19c4", pnlBp: 415 },
  ]);

  const [badges, setBadges] = useState<string[]>(["Risk Guardrail Starter"]);
  const [stopState, setStopState] = useState<StopState>("ACTIVE");
  const [stopMode, setStopMode] = useState<StopMode>("static_hint");
  const [stopLatencyMs, setStopLatencyMs] = useState<number>(18);
  const [mfaVerified, setMfaVerified] = useState<boolean>(false);

  const [hitlQueue, setHitlQueue] = useState<HitlItem[]>([
    {
      hitlId: "hitl-20261207-01",
      opaqueToken: "tok_cohort_88a1",
      flagReason: "MODEL_ARMOR_NON_ADVISORY_ESCALATION",
      redactedSnippet: "Asked for guaranteed return price target on VRTX-SIM.",
      status: "PENDING",
      version: 1,
    },
  ]);

  const [coachReply, setCoachReply] = useState<CoachReply | null>(null);

  const t = useCallback(
    (key: string, params?: Record<string, string | number>): string => {
      const template = BUNDLES[locale][key] ?? BUNDLES["en-US"][key] ?? key;
      if (!params) return template;
      return template.replace(/\{([a-zA-Z0-9_]+)\}/g, (_, name: string) =>
        Object.prototype.hasOwnProperty.call(params, name) ? String(params[name]) : `{${name}}`
      );
    },
    [locale]
  );

  const formatCurrencyBp = useCallback(
    (bp: number): string => {
      const intlLocale = locale === "pseudo-en" ? "en-US" : locale;
      return new Intl.NumberFormat(intlLocale, {
        style: "currency",
        currency: "USD",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(bp / 100);
    },
    [locale]
  );

  const formatPercentBp = useCallback(
    (bp: number): string => {
      const intlLocale = locale === "pseudo-en" ? "en-US" : locale;
      return new Intl.NumberFormat(intlLocale, {
        style: "percent",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
        signDisplay: "exceptZero",
      }).format(bp / 10000);
    },
    [locale]
  );

  const formatUtcTimestamp = useCallback(
    (iso: string): string => {
      const intlLocale = locale === "pseudo-en" ? "en-US" : locale;
      const d = new Date(iso);
      return (
        new Intl.DateTimeFormat(intlLocale, {
          year: "numeric",
          month: "short",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: false,
          timeZone: "UTC",
        }).format(d) + " UTC"
      );
    },
    [locale]
  );

  const palette = useMemo(
    () =>
      theme === "dark"
        ? {
            bg: "#0d1117",
            fg: "#f0f6fc",
            surface: "#161b22",
            accent: "#58a6ff",
            accentFg: "#0d1117",
            focus: "#79c0ff",
            border: "#30363d",
            dangerBg: "#991b1b",
            dangerFg: "#ffffff",
          }
        : {
            bg: "#f5f5f5",
            fg: "#111827",
            surface: "#ffffff",
            accent: "#1d4ed8",
            accentFg: "#ffffff",
            focus: "#1d4ed8",
            border: "#6b7280",
            dangerBg: "#991b1b",
            dangerFg: "#ffffff",
          },
    [theme]
  );

  const themeLabel = t(theme === "dark" ? "theme.dark" : "theme.light");
  const localeLabel = t(locale === "en-US" ? "locale.enUS" : "locale.pseudoEn");

  const handleSubmitOrder = (input: {
    ticker: string;
    side: "BUY" | "SELL";
    qty: number;
    limitPriceBp: number;
    idempotencyKey: string;
  }) => {
    const existing = orders.find((o) => o.idempotencyKey === input.idempotencyKey);
    if (existing) {
      const samePayload =
        existing.ticker === input.ticker &&
        existing.side === input.side &&
        existing.qty === input.qty &&
        existing.limitPriceBp === input.limitPriceBp;
      if (!samePayload) {
        setStatusMessage(t("errors.idempotencyConflict"));
        return;
      }
      setStatusMessage(
        t("trading.orderAccepted", {
          orderId: existing.orderId,
          ticker: existing.ticker,
          side: existing.side,
          qty: existing.qty,
          latencyMs: 32,
        })
      );
      return;
    }

    const orderId = `ord-sim-${orders.length + 1}`;
    const newOrder: PaperOrder = {
      orderId,
      idempotencyKey: input.idempotencyKey,
      ticker: input.ticker,
      side: input.side,
      qty: input.qty,
      limitPriceBp: input.limitPriceBp,
      status: "FILLED",
      version: 1,
    };
    setOrders((prev) => [newOrder, ...prev]);
    setVirtualCashBp((prev) =>
      input.side === "BUY"
        ? Math.max(0, prev - input.qty * input.limitPriceBp)
        : prev + input.qty * input.limitPriceBp
    );
    setPositions((prev) =>
      prev.map((pos) =>
        pos.ticker === input.ticker
          ? {
              ...pos,
              qty: input.side === "BUY" ? pos.qty + input.qty : Math.max(0, pos.qty - input.qty),
            }
          : pos
      )
    );
    setStatusMessage(
      t("trading.orderAccepted", {
        orderId,
        ticker: input.ticker,
        side: input.side,
        qty: input.qty,
        latencyMs: 34,
      })
    );
  };

  const handleCancelOrder = (orderId: string) => {
    setOrders((prev) =>
      prev.map((ord) =>
        ord.orderId === orderId ? { ...ord, status: "CANCELLED", version: ord.version + 1 } : ord
      )
    );
    setStatusMessage(t("trading.orderCancelled", { orderId }));
  };

  const handleAskCoach = (lessonId: string, prompt: string, forceStatic: boolean) => {
    if (!prompt.trim()) {
      setStatusMessage(t("errors.emptyPrompt"));
      return;
    }
    const useStatic = forceStatic || stopState === "HALTED";
    const route = useStatic ? "STATIC_HINT" : "PRIMARY_CLOUD";
    const reply: CoachReply = {
      answer: useStatic
        ? "Static Educational Hint: Limit orders cap worst-case execution price without guaranteeing fill speed."
        : "Educational Overview: Compare bid-ask spread width against limit price buffers during simulated liquidity shifts.",
      route,
      article50Disclosure: t("coach.art50Title"),
      nonAdvisoryDisclaimer: t("coach.art50Body"),
      hitlQueued: forceStatic,
      inputTokensPruned: Math.min(1500, Math.max(12, prompt.trim().split(/\s+/).length * 2)),
      outputTokens: useStatic ? 24 : 112,
      latencyMs: useStatic ? 42 : 410,
    };
    if (forceStatic) {
      setHitlQueue((prev) => [
        {
          hitlId: `hitl-20261207-${prev.length + 1}`,
          opaqueToken: "tok_cohort_88a1",
          flagReason: "MODEL_ARMOR_STATIC_FALLBACK",
          redactedSnippet: "Tokenized educational query queued for review.",
          status: "PENDING",
          version: 1,
        },
        ...prev,
      ]);
    }
    setCoachReply(reply);
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        backgroundColor: palette.bg,
        color: palette.fg,
        padding: "1rem",
      }}
    >
      <div style={{ maxWidth: "1120px", margin: "0 auto", display: "grid", gap: "1rem" }}>
        <header
          style={{
            backgroundColor: palette.surface,
            border: `1px solid ${palette.border}`,
            borderRadius: "0.625rem",
            padding: "1rem",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.75rem" }}>
            <div>
              <h1 style={{ margin: 0 }}>{t("app.title")}</h1>
              <p style={{ margin: "0.25rem 0 0" }}>{t("app.subtitle")}</p>
              <p style={{ margin: "0.25rem 0 0", fontSize: "0.875rem" }}>
                {t("app.domainBadge")} · {t("app.simulationDisclaimer")}
              </p>
            </div>
            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
              <button
                type="button"
                aria-label={`${themeLabel} - ${t("theme.toggleLabel")}`}
                onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
                style={{ outlineColor: palette.focus, minHeight: "44px", minWidth: "44px" }}
              >
                {themeLabel}
              </button>
              <button
                type="button"
                aria-label={`${localeLabel} - ${t("locale.toggleLabel")}`}
                onClick={() => setLocale((prev) => (prev === "en-US" ? "pseudo-en" : "en-US"))}
                style={{ outlineColor: palette.focus, minHeight: "44px", minWidth: "44px" }}
              >
                {localeLabel}
              </button>
              <button
                type="button"
                onClick={() => setStaleAsOf((prev) => (prev ? null : "2026-12-07T09:40:00Z"))}
                style={{ outlineColor: palette.focus, minHeight: "44px" }}
              >
                {staleAsOf ? t("stale.toggleClear") : t("stale.toggleEnable")}
              </button>
            </div>
          </div>
        </header>

        <section role="status" aria-live="polite" hidden={!staleAsOf}>
          {staleAsOf ? (
            <div style={{ border: `2px solid ${palette.border}`, padding: "0.75rem", borderRadius: "0.5rem" }}>
              <strong>{t("stale.bannerTitle")}</strong>
              <p style={{ margin: "0.25rem 0 0" }}>
                {t("stale.bannerMessage", { timestamp: formatUtcTimestamp(staleAsOf) })}
              </p>
            </div>
          ) : null}
        </section>

        <nav aria-label={t("nav.landmarkLabel")}>
          <div role="tablist" aria-label={t("nav.landmarkLabel")} style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
            {(["trading", "leaderboard", "academy", "coach", "moderator"] as TabKey[]).map((tab) => (
              <button
                key={tab}
                type="button"
                role="tab"
                aria-selected={activeTab === tab}
                onClick={() => setActiveTab(tab)}
                style={{
                  minHeight: "44px",
                  backgroundColor: activeTab === tab ? palette.accent : palette.surface,
                  color: activeTab === tab ? palette.accentFg : palette.fg,
                }}
              >
                {t(`nav.${tab}`)}
              </button>
            ))}
          </div>
        </nav>

        <div role="status" aria-live="polite">
          {statusMessage}
        </div>

        <main id="main-content" tabIndex={-1} aria-label={t("a11y.mainRegionLabel")}>
          {activeTab === "trading" ? (
            <OrderTicket
              t={t}
              formatCurrencyBp={formatCurrencyBp}
              virtualCashBp={virtualCashBp}
              scenarioMode={scenarioMode}
              onScenarioChange={setScenarioMode}
              positions={positions}
              orders={orders}
              onSubmitOrder={handleSubmitOrder}
              onCancelOrder={handleCancelOrder}
            />
          ) : null}
          {activeTab === "leaderboard" ? (
            <LeaderboardPanel
              t={t}
              formatPercentBp={formatPercentBp}
              cohort={cohort}
              entries={leaderboard}
              onCohortChange={(nextCohort) => {
                setCohort(nextCohort);
                setStatusMessage(t("leaderboard.refreshed", { cohort: nextCohort, count: leaderboard.length }));
              }}
            />
          ) : null}
          {activeTab === "academy" ? (
            <AcademyCourses
              t={t}
              badges={badges}
              onUnlockBadge={(badge) => setBadges((prev) => (prev.includes(badge) ? prev : [...prev, badge]))}
              onStatus={setStatusMessage}
            />
          ) : null}
          {activeTab === "coach" ? (
            <AiCoachDrawer t={t} reply={coachReply} onAsk={handleAskCoach} />
          ) : null}
          {activeTab === "moderator" ? (
            <InstructorHitlConsole
              t={t}
              mfaVerified={mfaVerified}
              onVerifyMfa={() => {
                setMfaVerified(true);
                setStatusMessage(t("hitl.mfaVerifiedStatus"));
              }}
              stopState={stopState}
              stopMode={stopMode}
              stopLatencyMs={stopLatencyMs}
              onToggleStop={(nextState, nextMode, reason) => {
                if (!mfaVerified) {
                  setStatusMessage(t("hitl.mfaRequiredError"));
                  return;
                }
                if (!reason.trim()) {
                  setStatusMessage(t("errors.emptyRationale"));
                  return;
                }
                setStopState(nextState);
                setStopMode(nextMode);
                setStopLatencyMs(24);
              }}
              hitlQueue={hitlQueue}
              onDecideHitl={(hitlId, decision, rationale) => {
                if (!mfaVerified) {
                  setStatusMessage(t("hitl.mfaRequiredError"));
                  return;
                }
                if (!rationale.trim()) {
                  setStatusMessage(t("errors.emptyRationale"));
                  return;
                }
                setHitlQueue((prev) =>
                  prev.map((item) =>
                    item.hitlId === hitlId
                      ? { ...item, status: decision, version: item.version + 1 }
                      : item
                  )
                );
                setStatusMessage(t("hitl.decisionApplied", { hitlId, decision, version: 2 }));
              }}
            />
          ) : null}
        </main>
      </div>
    </div>
  );
}
