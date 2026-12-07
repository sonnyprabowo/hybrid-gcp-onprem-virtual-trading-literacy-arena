"use client";

import React, { useState } from "react";

interface AcademyCoursesProps {
  t: (key: string, params?: Record<string, string | number>) => string;
  badges: string[];
  onUnlockBadge: (badge: string) => void;
  onStatus: (message: string) => void;
}

const COURSES = [
  { id: "course-risk-01", title: "Risk Management & Position Sizing", badge: "Risk Guardrail Starter" },
  { id: "course-limit-02", title: "Limit Orders & Slippage Control", badge: "Limit Order Mastery" },
  { id: "course-crash-03", title: "Market Crash Replay Resilience", badge: "Crash Replay Survivor" },
];

export function AcademyCourses({
  t,
  badges,
  onUnlockBadge,
  onStatus,
}: AcademyCoursesProps) {
  const [selectedChoice, setSelectedChoice] = useState<string>("safe");

  const handleQuizSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (selectedChoice === "safe") {
      const badge = "Limit Order Mastery";
      onUnlockBadge(badge);
      onStatus(t("academy.quizPassed", { badge }));
    } else {
      onStatus(t("academy.quizRetry"));
    }
  };

  return (
    <section aria-labelledby="academy-heading">
      <h2 id="academy-heading">{t("academy.heading")}</h2>
      <p>
        {t("academy.domainInfo")} (<a href="https://academy.example.com">academy.example.com</a>)
      </p>

      <ul>
        {COURSES.map((c) => (
          <li key={c.id}>
            <strong>{c.title}</strong> ({c.badge})
          </li>
        ))}
      </ul>

      <h3>{t("academy.quizHeading")}</h3>
      <form onSubmit={handleQuizSubmit}>
        <fieldset>
          <legend>{t("academy.quizQuestion")}</legend>
          <div>
            <input
              id="quiz-safe"
              name="quiz-answer"
              type="radio"
              value="safe"
              checked={selectedChoice === "safe"}
              onChange={(e) => setSelectedChoice(e.target.value)}
            />
            <label htmlFor="quiz-safe">{t("academy.quizOptionSafe")}</label>
          </div>
          <div>
            <input
              id="quiz-unsafe"
              name="quiz-answer"
              type="radio"
              value="unsafe"
              checked={selectedChoice === "unsafe"}
              onChange={(e) => setSelectedChoice(e.target.value)}
            />
            <label htmlFor="quiz-unsafe">{t("academy.quizOptionUnsafe")}</label>
          </div>
        </fieldset>
        <button type="submit">{t("academy.quizSubmit")}</button>
      </form>

      <h3>{t("academy.badgesHeading")}</h3>
      <ul>
        {badges.map((b) => (
          <li key={b}>{b}</li>
        ))}
      </ul>

      <h3>{t("academy.dsarHeading")}</h3>
      <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
        <button
          type="button"
          onClick={() => onStatus(t("academy.dsarExported", { token: "tok_cohort_88a1" }))}
        >
          {t("academy.dsarExport")}
        </button>
        <button
          type="button"
          onClick={() => onStatus(t("academy.dsarDeleted", { token: "tok_cohort_88a1" }))}
        >
          {t("academy.dsarDelete")}
        </button>
      </div>
    </section>
  );
}
