"use client";

import React, { useState } from "react";

export type StopState = "ACTIVE" | "HALTED";
export type StopMode = "static_hint" | "local_vllm";

export interface HitlItem {
  hitlId: string;
  opaqueToken: string;
  flagReason: string;
  redactedSnippet: string;
  status: "PENDING" | "APPROVED_RELEASE" | "REJECTED_STATIC_ONLY";
  version: number;
}

interface InstructorHitlConsoleProps {
  t: (key: string, params?: Record<string, string | number>) => string;
  mfaVerified: boolean;
  onVerifyMfa: () => void;
  stopState: StopState;
  stopMode: StopMode;
  stopLatencyMs: number;
  onToggleStop: (nextState: StopState, mode: StopMode, reason: string) => void;
  hitlQueue: HitlItem[];
  onDecideHitl: (
    hitlId: string,
    decision: "APPROVED_RELEASE" | "REJECTED_STATIC_ONLY",
    rationale: string
  ) => void;
}

export function InstructorHitlConsole({
  t,
  mfaVerified,
  onVerifyMfa,
  stopState,
  stopMode,
  stopLatencyMs,
  onToggleStop,
  hitlQueue,
  onDecideHitl,
}: InstructorHitlConsoleProps) {
  const [mfaCode, setMfaCode] = useState<string>("849201");
  const [selectedMode, setSelectedMode] = useState<StopMode>(stopMode);
  const [stopReason, setStopReason] = useState<string>("Scheduled safety drill");
  const [rationale, setRationale] = useState<string>(
    "Verified non-advisory compliance and static educational hint."
  );

  return (
    <section aria-labelledby="hitl-heading">
      <h2 id="hitl-heading">{t("hitl.heading")}</h2>

      <div>
        <h3>{t("hitl.mfaTitle")}</h3>
        <label htmlFor="mfa-code-input">{t("hitl.mfaLabel")}</label>
        <input
          id="mfa-code-input"
          type="text"
          value={mfaCode}
          onChange={(e) => setMfaCode(e.target.value)}
        />
        <button type="button" onClick={onVerifyMfa}>
          {t("hitl.mfaVerifyButton")}
        </button>
        <p role="status" aria-live="polite">
          {mfaVerified ? t("hitl.mfaVerifiedStatus") : t("hitl.mfaRequiredError")}
        </p>
      </div>

      <div>
        <h3>{t("hitl.stopHeading")}</h3>
        <p role="alert" aria-live="assertive">
          {t("hitl.stopAssertiveNotice", {
            state: stopState === "HALTED" ? t("hitl.stopHalted") : t("hitl.stopActive"),
            mode: stopMode,
            latencyMs: stopLatencyMs,
          })}
        </p>

        <label htmlFor="stop-mode-select">{t("hitl.stopModeLabel")}</label>
        <select
          id="stop-mode-select"
          value={selectedMode}
          onChange={(e) => setSelectedMode(e.target.value as StopMode)}
        >
          <option value="static_hint">static_hint</option>
          <option value="local_vllm">local_vllm</option>
        </select>

        <label htmlFor="stop-reason-input">{t("hitl.stopReasonLabel")}</label>
        <input
          id="stop-reason-input"
          type="text"
          maxLength={500}
          value={stopReason}
          onChange={(e) => setStopReason(e.target.value)}
        />

        <button
          type="button"
          onClick={() =>
            onToggleStop(stopState === "ACTIVE" ? "HALTED" : "ACTIVE", selectedMode, stopReason)
          }
        >
          {stopState === "ACTIVE" ? t("hitl.stopHaltButton") : t("hitl.stopResumeButton")}
        </button>
      </div>

      <div>
        <h3>{t("hitl.queueHeading")}</h3>
        <label htmlFor="hitl-rationale-input">{t("hitl.rationaleLabel")}</label>
        <textarea
          id="hitl-rationale-input"
          rows={2}
          maxLength={1000}
          value={rationale}
          onChange={(e) => setRationale(e.target.value)}
        />

        {hitlQueue.map((item) => (
          <article key={item.hitlId}>
            <p>
              <strong>{item.hitlId}</strong> · {item.opaqueToken} · {item.flagReason} ·{" "}
              {item.status} (v{item.version})
            </p>
            <p>{item.redactedSnippet}</p>
            <button
              type="button"
              onClick={() => onDecideHitl(item.hitlId, "APPROVED_RELEASE", rationale)}
            >
              {t("hitl.approveButton")}
            </button>
            <button
              type="button"
              onClick={() => onDecideHitl(item.hitlId, "REJECTED_STATIC_ONLY", rationale)}
            >
              {t("hitl.rejectButton")}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
