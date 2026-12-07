"use client";

import React, { useState } from "react";

export interface CoachReply {
  answer: string;
  route: "PRIMARY_CLOUD" | "ONPREM_VLLM" | "STATIC_HINT";
  article50Disclosure: string;
  nonAdvisoryDisclaimer: string;
  hitlQueued: boolean;
  inputTokensPruned: number;
  outputTokens: number;
  latencyMs: number;
}

interface AiCoachDrawerProps {
  t: (key: string, params?: Record<string, string | number>) => string;
  reply: CoachReply | null;
  onAsk: (lessonId: string, prompt: string, forceStatic: boolean) => void;
}

export function AiCoachDrawer({ t, reply, onAsk }: AiCoachDrawerProps) {
  const [lessonId, setLessonId] = useState<string>("lesson-risk-01");
  const [prompt, setPrompt] = useState<string>(
    "Explain why position sizing caps single-ticker exposure in VRTX-SIM."
  );

  return (
    <section aria-labelledby="coach-heading">
      <h2 id="coach-heading">{t("coach.heading")}</h2>

      <div role="region" aria-live="polite" aria-label={t("coach.art50Title")}>
        <strong>{t("coach.art50Title")}</strong>
        <p>{t("coach.art50Body")}</p>
        <p>{t("coach.piiNotice")}</p>
      </div>

      <div style={{ display: "grid", gap: "0.75rem", maxWidth: "620px" }}>
        <label htmlFor="coach-lesson-select">{t("coach.lessonLabel")}</label>
        <select
          id="coach-lesson-select"
          value={lessonId}
          onChange={(e) => setLessonId(e.target.value)}
        >
          <option value="lesson-risk-01">lesson-risk-01</option>
          <option value="lesson-liquidity-02">lesson-liquidity-02</option>
          <option value="lesson-crash-03">lesson-crash-03</option>
        </select>

        <label htmlFor="coach-prompt-input">{t("coach.promptLabel")}</label>
        <textarea
          id="coach-prompt-input"
          rows={3}
          maxLength={6000}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
        />

        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          <button type="button" onClick={() => onAsk(lessonId, prompt, false)}>
            {t("coach.askButton")}
          </button>
          <button type="button" onClick={() => onAsk(lessonId, prompt, true)}>
            {t("coach.staticTriggerButton")}
          </button>
        </div>
      </div>

      <div role="status" aria-live="polite">
        {reply ? (
          <div>
            {reply.route === "STATIC_HINT" ? (
              <div>
                <strong>{t("coach.staticHintTitle")}</strong>
                <p>
                  {t("coach.staticHintBanner", {
                    latencyMs: reply.latencyMs,
                    reason: reply.hitlQueued ? "HITL_QUEUED" : "STOP_BUTTON_OR_FALLBACK",
                  })}
                </p>
              </div>
            ) : null}
            <p>
              {t("coach.routeLabel", {
                route: reply.route,
                inTokens: reply.inputTokensPruned,
                outTokens: reply.outputTokens,
              })}
            </p>
            <p>{reply.answer}</p>
          </div>
        ) : null}
      </div>
    </section>
  );
}
