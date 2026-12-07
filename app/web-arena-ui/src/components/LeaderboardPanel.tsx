"use client";

import React from "react";

export interface LeaderboardEntry {
  rank: number;
  opaqueLearnerToken: string;
  pnlBp: number;
}

interface LeaderboardPanelProps {
  t: (key: string, params?: Record<string, string | number>) => string;
  formatPercentBp: (bp: number) => string;
  cohort: string;
  entries: LeaderboardEntry[];
  onCohortChange: (nextCohort: string) => void;
}

export function LeaderboardPanel({
  t,
  formatPercentBp,
  cohort,
  entries,
  onCohortChange,
}: LeaderboardPanelProps) {
  return (
    <section aria-labelledby="leaderboard-heading">
      <h2 id="leaderboard-heading">{t("leaderboard.heading")}</h2>
      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "center" }}>
        <label htmlFor="cohort-select">{t("leaderboard.cohortLabel")}</label>
        <select
          id="cohort-select"
          value={cohort}
          onChange={(e) => onCohortChange(e.target.value)}
        >
          <option value="cohort-2026-fall">cohort-2026-fall</option>
          <option value="cohort-open-arena">cohort-open-arena</option>
        </select>
        <button type="button" onClick={() => onCohortChange(cohort)}>
          {t("leaderboard.refreshButton")}
        </button>
      </div>

      <table>
        <thead>
          <tr>
            <th scope="col">{t("leaderboard.colRank")}</th>
            <th scope="col">{t("leaderboard.colLearner")}</th>
            <th scope="col">{t("leaderboard.colPnl")}</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.opaqueLearnerToken}>
              <td>{entry.rank}</td>
              <td>{entry.opaqueLearnerToken}</td>
              <td>{formatPercentBp(entry.pnlBp)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
