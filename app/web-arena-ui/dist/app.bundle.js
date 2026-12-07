(function () {
  "use strict";

  var LOCALES = {
  "en-US": {
    "app.title": "Virtual Trading & AI Financial-Literacy Arena",
    "app.subtitle": "Simulated paper trading on synthetic tickers VRTX-SIM, SOLR-SIM, and ACME with AI literacy coaching",
    "app.domainBadge": "arena.example.com | academy.example.com",
    "app.simulationDisclaimer": "Virtual simulation only: zero real-money execution, custody, or settlement.",
    "a11y.skipToMain": "Skip to main workspace",
    "a11y.mainRegionLabel": "Virtual trading and AI literacy arena workspace",
    "nav.landmarkLabel": "Arena primary navigation",
    "nav.trading": "Paper Trading",
    "nav.leaderboard": "Leaderboard",
    "nav.academy": "Academy & DSAR",
    "nav.coach": "AI Coach",
    "nav.moderator": "Instructor HITL & AI Stop",
    "theme.toggleLabel": "Switch color theme",
    "theme.dark": "Dark",
    "theme.light": "Light",
    "locale.toggleLabel": "Switch interface locale",
    "locale.enUS": "en-US",
    "locale.pseudoEn": "pseudo-en",
    "stale.bannerTitle": "Regional Redis cache fallback active",
    "stale.bannerMessage": "Primary store telemetry delayed; serving cached regional snapshot as of {timestamp}.",
    "stale.toggleEnable": "Simulate Stale Redis Cache",
    "stale.toggleClear": "Restore Live Stream",
    "trading.heading": "Simulated Paper Order Ticket",
    "trading.scenarioLabel": "Market Simulation Mode",
    "trading.scenarioLive": "Live Sanitized Synthetic Feed",
    "trading.scenario1987": "Crash Replay: 1987 Liquidity Shock",
    "trading.scenario2008": "Crash Replay: 2008 Credit Stress",
    "trading.scenario2020": "Crash Replay: 2020 Volatility Spike",
    "trading.virtualCashLabel": "Virtual Cash Balance: {cash}",
    "trading.tickerLabel": "Synthetic Ticker",
    "trading.sideLabel": "Order Side",
    "trading.sideBuy": "BUY",
    "trading.sideSell": "SELL",
    "trading.qtyLabel": "Order Quantity (1..100000)",
    "trading.limitPriceLabel": "Limit Price (basis points)",
    "trading.idempotencyLabel": "Idempotency Key",
    "trading.submitButton": "Submit Paper Order",
    "trading.cancelButton": "Cancel Order",
    "trading.positionsHeading": "Virtual Portfolio Positions",
    "trading.fillsHeading": "Recent Paper Fills",
    "trading.colTicker": "Ticker",
    "trading.colQty": "Qty",
    "trading.colAvgCost": "Avg Cost",
    "trading.colLastPrice": "Last Price",
    "trading.colOrderId": "Order ID",
    "trading.colStatus": "Status",
    "trading.orderAccepted": "Paper order {orderId} ({ticker} {side} {qty}) settled in {latencyMs} ms.",
    "trading.orderCancelled": "Order {orderId} cancelled idempotently.",
    "leaderboard.heading": "Sub-Second Cohort Leaderboard",
    "leaderboard.cohortLabel": "Tournament Cohort",
    "leaderboard.refreshButton": "Refresh Cohort Ranks",
    "leaderboard.colRank": "Rank",
    "leaderboard.colLearner": "Opaque Learner Token",
    "leaderboard.colPnl": "Simulated PnL",
    "leaderboard.refreshed": "Leaderboard synchronized for {cohort} ({count} ranked learners).",
    "academy.heading": "Academy Courses, Quizzes & Badges",
    "academy.domainInfo": "Curriculum hosted at academy.example.com",
    "academy.quizHeading": "Adaptive Literacy Checkpoint",
    "academy.quizQuestion": "Why does a limit order include a ceiling or floor price during simulated volatility?",
    "academy.quizOptionSafe": "To bound execution price and protect against slippage",
    "academy.quizOptionUnsafe": "To bypass virtual cash balance checks",
    "academy.quizSubmit": "Verify Quiz Answer",
    "academy.quizPassed": "Checkpoint passed! Badge unlocked: {badge}.",
    "academy.quizRetry": "Review limit-order price protection and try again.",
    "academy.badgesHeading": "Earned Achievement Badges",
    "academy.dsarHeading": "Learner Data Privacy (DSAR)",
    "academy.dsarExport": "Export My Portfolio & Badges (JSON)",
    "academy.dsarDelete": "Hard-Delete My Learner Data",
    "academy.dsarExported": "DSAR export bundle prepared for {token} (zero raw PII or secrets).",
    "academy.dsarDeleted": "DSAR cascading hard-delete completed for {token}.",
    "coach.heading": "AI Financial-Literacy Coach",
    "coach.art50Title": "EU AI Act Article 50 Transparency & Non-Advisory Notice",
    "coach.art50Body": "You are interacting with an automated AI literacy assistant. All responses are educational simulations only and are not investment or financial advice.",
    "coach.staticHintTitle": "Instant Safe Static Hint Active (< 200 ms)",
    "coach.staticHintBanner": "Deterministic educational hint delivered in {latencyMs} ms ({reason}). Flagged prompts are held for instructor review.",
    "coach.lessonLabel": "Academy Lesson",
    "coach.promptLabel": "Tokenized Educational Question (<= 1,500 input tokens)",
    "coach.askButton": "Ask AI Literacy Coach",
    "coach.staticTriggerButton": "Trigger Flagged Prompt (< 200 ms Static Hint)",
    "coach.routeLabel": "Inference Route: {route} | Tokens: {inTokens} in / {outTokens} out",
    "coach.piiNotice": "Institutional cohort prompts are redacted locally before cloud egress (zero raw PII).",
    "hitl.heading": "Instructor HITL Moderation & Emergency Stop Console",
    "hitl.mfaTitle": "OIDC + MFA Verification Gate",
    "hitl.mfaLabel": "Instructor MFA One-Time Code",
    "hitl.mfaVerifyButton": "Verify Moderator MFA",
    "hitl.mfaVerifiedStatus": "Moderator MFA verified (zero raw student PII accessible).",
    "hitl.mfaRequiredError": "Moderator OIDC + MFA verification is required before moderating or toggling AI stop.",
    "hitl.stopHeading": "Emergency AI Stop-Button (<= 50 ms Halt)",
    "hitl.stopStateLabel": "Cloud AI Inference State",
    "hitl.stopActive": "ACTIVE",
    "hitl.stopHalted": "HALTED",
    "hitl.stopModeLabel": "Fallback Dispatch Mode",
    "hitl.stopReasonLabel": "Audit Log Reason (36-month WORM store)",
    "hitl.stopHaltButton": "Engage Emergency AI Stop",
    "hitl.stopResumeButton": "Resume Cloud AI Inference",
    "hitl.stopAssertiveNotice": "Cloud AI status is {state} (mode: {mode}, propagation: {latencyMs} ms). Paper matching and leaderboards remain operational.",
    "hitl.queueHeading": "Pre-Response HITL Approval Queue (30-day snippet TTL)",
    "hitl.rationaleLabel": "Moderator Decision Rationale",
    "hitl.approveButton": "Approve Release",
    "hitl.rejectButton": "Reject (Static Hint Only)",
    "hitl.decisionApplied": "HITL ticket {hitlId} updated to {decision} (version {version}).",
    "errors.invalidTicker": "Invalid synthetic ticker; allowed symbols are VRTX-SIM, SOLR-SIM, and ACME.",
    "errors.invalidQty": "Order quantity must be an integer between 1 and 100000.",
    "errors.invalidPrice": "Limit price must be a positive basis-point integer.",
    "errors.idempotencyConflict": "Idempotency conflict (409): payload does not match original order for this key.",
    "errors.emptyPrompt": "Enter a tokenized educational question before asking the AI Coach.",
    "errors.emptyRationale": "Provide a moderator rationale (<= 1,000 characters) for the audit log."
  },
  "pseudo-en": {
    "app.title": "[~Vîrtûâl Trâdîng & ÂÎ Fînâncîâl-Lîtérâcy Ârénâ ~~~ Éxpândéd UI Header Téxt]",
    "app.subtitle": "[~Sîmûlâtéd pâpér trâdîng ôn synthétîc tîckérs VRTX-SIM, SOLR-SIM, ând ACME wîth ÂÎ lîtérâcy côâchîng ~~~ Éxpândéd +45% Pséûdô-Lôcâlîzâtîôn Sûbtîtlé Strîng]",
    "app.domainBadge": "[~arena.example.com | academy.example.com ~~~ Éxpândéd Dômâîn Bâdgé Strîng]",
    "app.simulationDisclaimer": "[~Vîrtûâl sîmûlâtîôn ônly: zérô réâl-mônéy éxécûtîôn, cûstôdy, ôr séttlémént. ~~~ Éxpândéd Dîsclâîmér Nôtîcé Strîng]",
    "a11y.skipToMain": "[~Skîp tô mâîn wôrkspâcé ~~~ Éxpândéd]",
    "a11y.mainRegionLabel": "[~Vîrtûâl trâdîng ând ÂÎ lîtérâcy ârénâ wôrkspâcé ~~~ Éxpândéd Régîôn Lâbél]",
    "nav.landmarkLabel": "[~Ârénâ prîmâry nâvîgâtîôn ~~~ Éxpândéd Nâv]",
    "nav.trading": "[~Pâpér Trâdîng ~~~ Éxpândéd]",
    "nav.leaderboard": "[~Léâdérbôârd ~~~ Éxpândéd]",
    "nav.academy": "[~Âcâdémy & DSÂR ~~~ Éxpândéd]",
    "nav.coach": "[~ÂÎ Côâch ~~~ Éxpândéd]",
    "nav.moderator": "[~Înstrûctôr HÎTL & ÂÎ Stôp ~~~ Éxpândéd Tâb]",
    "theme.toggleLabel": "[~Swîtch côlôr thémé ~~~ Éxpândéd]",
    "theme.dark": "[~Dârk ~~~]",
    "theme.light": "[~Lîght ~~~]",
    "locale.toggleLabel": "[~Swîtch întérfâcé lôcâlé ~~~ Éxpândéd]",
    "locale.enUS": "[~én-US ~~~]",
    "locale.pseudoEn": "[~pséûdô-én ~~~]",
    "stale.bannerTitle": "[~Régîônâl Rédîs câché fâllbâck âctîvé ~~~ Éxpândéd Bânnér Tîtlé]",
    "stale.bannerMessage": "[~Prîmâry stôré télémétry délâyéd; sérvîng câchéd régîônâl snâpshôt âs ôf {timestamp}. ~~~ Éxpândéd Fâllbâck Télémetry Mêssâgé Strîng]",
    "stale.toggleEnable": "[~Sîmûlâté Stâlé Rédîs Câché ~~~ Éxpândéd]",
    "stale.toggleClear": "[~Réstôré Lîvé Stréâm ~~~ Éxpândéd]",
    "trading.heading": "[~Sîmûlâtéd Pâpér Ôrdér Tîckét ~~~ Éxpândéd Héâdîng]",
    "trading.scenarioLabel": "[~Mârkét Sîmûlâtîôn Môdé ~~~ Éxpândéd]",
    "trading.scenarioLive": "[~Lîvé Sânîtîzéd Synthétîc Fééd ~~~ Éxpândéd Môdé]",
    "trading.scenario1987": "[~Crâsh Réplây: 1987 Lîqûîdîty Shôck ~~~ Éxpândéd Môdé]",
    "trading.scenario2008": "[~Crâsh Réplây: 2008 Crédît Stréss ~~~ Éxpândéd Môdé]",
    "trading.scenario2020": "[~Crâsh Réplây: 2020 Vôlâtîlîty Spîké ~~~ Éxpândéd Môdé]",
    "trading.virtualCashLabel": "[~Vîrtûâl Câsh Bâlâncé: {cash} ~~~ Éxpândéd Bâlâncé]",
    "trading.tickerLabel": "[~Synthétîc Tîckér ~~~ Éxpândéd]",
    "trading.sideLabel": "[~Ôrdér Sîdé ~~~ Éxpândéd]",
    "trading.sideBuy": "[~BÛY ~]",
    "trading.sideSell": "[~SÉLL ~~]",
    "trading.qtyLabel": "[~Ôrdér Qûântîty (1..100000) ~~~ Éxpândéd Lâbél]",
    "trading.limitPriceLabel": "[~Lîmît Prîcé (bâsîs pôînts) ~~~ Éxpândéd Lâbél]",
    "trading.idempotencyLabel": "[~Îdémpôténcy Kéy ~~~ Éxpândéd]",
    "trading.submitButton": "[~Sûbmît Pâpér Ôrdér ~~~ Éxpândéd]",
    "trading.cancelButton": "[~Câncél Ôrdér ~~~ Éxpândéd]",
    "trading.positionsHeading": "[~Vîrtûâl Pôrtfôlîô Pôsîtîôns ~~~ Éxpândéd]",
    "trading.fillsHeading": "[~Récént Pâpér Fîlls ~~~ Éxpândéd]",
    "trading.colTicker": "[~Tîckér ~~~]",
    "trading.colQty": "[~Qty ~~]",
    "trading.colAvgCost": "[~Âvg Côst ~~~]",
    "trading.colLastPrice": "[~Lâst Prîcé ~~~~]",
    "trading.colOrderId": "[~Ôrdér ÎD ~~~]",
    "trading.colStatus": "[~Stâtûs ~~~]",
    "trading.orderAccepted": "[~Pâpér ôrdér {orderId} ({ticker} {side} {qty}) séttléd în {latencyMs} ms. ~~~ Éxpândéd Cônfîrmâtîôn Strîng]",
    "trading.orderCancelled": "[~Ôrdér {orderId} câncélléd îdémpôténtly. ~~~ Éxpândéd]",
    "leaderboard.heading": "[~Sûb-Sécônd Côhôrt Léâdérbôârd ~~~ Éxpândéd Héâdîng]",
    "leaderboard.cohortLabel": "[~Tôûrnâmént Côhôrt ~~~ Éxpândéd]",
    "leaderboard.refreshButton": "[~Réfrésh Côhôrt Rânks ~~~ Éxpândéd]",
    "leaderboard.colRank": "[~Rânk ~~~]",
    "leaderboard.colLearner": "[~Ôpâqûé Léârnér Tôkén ~~~ Éxpândéd]",
    "leaderboard.colPnl": "[~Sîmûlâtéd PnL ~~~ Éxpândéd]",
    "leaderboard.refreshed": "[~Léâdérbôârd synchrônîzéd fôr {cohort} ({count} rânkéd léârnér$). ~~~ Éxpândéd Synchrônîzâtîôn Nôtîcé]",
    "academy.heading": "[~Âcâdémy Côûrsés, Qûîzzés & Bâdgés ~~~ Éxpândéd Héâdîng]",
    "academy.domainInfo": "[~Cûrrîcûlûm hôstéd ât academy.example.com ~~~ Éxpândéd Dômâîn Strîng]",
    "academy.quizHeading": "[~Âdâptîvé Lîtérâcy Chéckpôînt ~~~ Éxpândéd Héâdîng]",
    "academy.quizQuestion": "[~Why dôés â lîmît ôrdér înclûdé â céîlîng ôr flôôr prîcé dûrîng sîmûlâtéd vôlâtîlîty? ~~~ Éxpândéd Âdâptîvé Qûéstîôn Strîng Fôr Lâyôût]",
    "academy.quizOptionSafe": "[~Tô bôûnd éxécûtîôn prîcé ând prôtéct âgâînst slîppâgé ~~~ Éxpândéd Sâfé Ôptîôn Strîng]",
    "academy.quizOptionUnsafe": "[~Tô bypâss vîrtûâl câsh bâlâncé chécks ~~~ Éxpândéd Ôptîôn]",
    "academy.quizSubmit": "[~Vérîfy Qûîz Ânswér ~~~ Éxpândéd]",
    "academy.quizPassed": "[~Chéckpôînt pâsséd! Bâdgé ûnlôckéd: {badge}. ~~~ Éxpândéd Bâdgé Nôtîcé]",
    "academy.quizRetry": "[~Révîéw lîmît-ôrdér prîcé prôtéctîôn ând try âgâîn. ~~~ Éxpândéd Fêêdbâck Strîng]",
    "academy.badgesHeading": "[~Éârnéd Âchîévémént Bâdgés ~~~ Éxpândéd]",
    "academy.dsarHeading": "[~Léârnér Dâtâ Prîvâcy (DSÂR) ~~~ Éxpândéd]",
    "academy.dsarExport": "[~Éxpôrt My Pôrtfôlîô & Bâdgés (JSÔN) ~~~ Éxpândéd Bûttôn]",
    "academy.dsarDelete": "[~Hârd-Délété My Léârnér Dâtâ ~~~ Éxpândéd Bûttôn]",
    "academy.dsarExported": "[~DSÂR éxpôrt bûndlé prépâréd fôr {token} (zérô râw PÎÎ ôr sécréts). ~~~ Éxpândéd DSÂR Éxpôrt Cônfîrmâtîôn]",
    "academy.dsarDeleted": "[~DSÂR câscâdîng hârd-délété cômplétéd fôr {token}. ~~~ Éxpândéd Cônfîrmâtîôn]",
    "coach.heading": "[~ÂÎ Fînâncîâl-Lîtérâcy Côâch ~~~ Éxpândéd Héâdîng]",
    "coach.art50Title": "[~ÉÛ ÂÎ Âct Ârtîclé 50 Trânspâréncy & Nôn-Âdvîsôry Nôtîcé ~~~ Éxpândéd Rêgûlâtôry Tîtlé]",
    "coach.art50Body": "[~Yôû âré întérâctîng wîth ân âûtômâtéd ÂÎ lîtérâcy âssîstânt. Âll réspônsés âré édûcâtîônâl sîmûlâtîôns ônly ând âré nôt învéstmént ôr fînâncîâl âdvîcé. ~~~ Éxpândéd Ârtîclé 50 Dîsclâîmér Strîng Fôr Rêspônsîvé Lâyôût Vêrîfîcâtîôn]",
    "coach.staticHintTitle": "[~Înstânt Sâfé Stâtîc Hînt Âctîvé (< 200 ms) ~~~ Éxpândéd Fâllbâck Tîtlé]",
    "coach.staticHintBanner": "[~Détérmînîstîc édûcâtîônâl hînt délîvéréd în {latencyMs} ms ({reason}). Flâggéd prômpts âré héld fôr înstrûctôr révéw. ~~~ Éxpândéd Stâtîc Hînt Bânnér Nôtîcé Fôr Lâyôût]",
    "coach.lessonLabel": "[~Âcâdémy Léssôn ~~~ Éxpândéd]",
    "coach.promptLabel": "[~Tôkénîzéd Édûcâtîônâl Qûéstîôn (<= 1,500 înpût tôkéns) ~~~ Éxpândéd Înpût Lâbél]",
    "coach.askButton": "[~Âsk ÂÎ Lîtérâcy Côâch ~~~ Éxpândéd]",
    "coach.staticTriggerButton": "[~Trîggér Flâggéd Prômpt (< 200 ms Stâtîc Hînt) ~~~ Éxpândéd Bûttôn Lâbél]",
    "coach.routeLabel": "[~Înféréncé Rôûté: {route} | Tôkéns: {inTokens} în / {outTokens} ôût ~~~ Éxpândéd Télémetry Mêtrîc Strîng]",
    "coach.piiNotice": "[~Înstîtûtîônâl côhôrt prômpts âré rédâctéd lôcâlly béfôré clôûd égréss (zérô râw PÎÎ). ~~~ Éxpândéd PÎÎ Prôtéctîôn Nôtîcé Strîng]",
    "hitl.heading": "[~Înstrûctôr HÎTL Môdérâtîôn & Émérgéncy Stôp Cônsôlé ~~~ Éxpândéd Héâdîng Strîng]",
    "hitl.mfaTitle": "[~ÔÎDC + MFÂ Vérîfîcâtîôn Gâté ~~~ Éxpândéd Gâté]",
    "hitl.mfaLabel": "[~Înstrûctôr MFÂ Ôné-Tîmé Côdé ~~~ Éxpândéd Lâbél]",
    "hitl.mfaVerifyButton": "[~Vérîfy Môdérâtôr MFÂ ~~~ Éxpândéd]",
    "hitl.mfaVerifiedStatus": "[~Môdérâtôr MFÂ vérîfîéd (zérô râw stûdént PÎÎ âccéssîblé). ~~~ Éxpândéd Âûth Stâtûs Nôtîcé]",
    "hitl.mfaRequiredError": "[~Môdérâtôr ÔÎDC + MFÂ vérîfîcâtîôn îs réqûîréd béfôré môdérâtîng ôr tôgglîng ÂÎ stôp. ~~~ Éxpândéd Fâîl-Clôséd Érrôr Mêssâgé Strîng]",
    "hitl.stopHeading": "[~Émérgéncy ÂÎ Stôp-Bûttôn (<= 50 ms Hâlt) ~~~ Éxpândéd Héâdîng]",
    "hitl.stopStateLabel": "[~Clôûd ÂÎ Înféréncé Stâté ~~~ Éxpândéd]",
    "hitl.stopActive": "[~ÂCTÎVÉ ~~~]",
    "hitl.stopHalted": "[~HÂLTÉD ~~~]",
    "hitl.stopModeLabel": "[~Fâllbâck Dîspâtch Môdé ~~~ Éxpândéd]",
    "hitl.stopReasonLabel": "[~Âûdît Lôg Réâsôn (36-mônth WÔRM stôré) ~~~ Éxpândéd Lâbél]",
    "hitl.stopHaltButton": "[~Éngâgé Émérgéncy ÂÎ Stôp ~~~ Éxpândéd]",
    "hitl.stopResumeButton": "[~Résûmé Clôûd ÂÎ Înféréncé ~~~ Éxpândéd]",
    "hitl.stopAssertiveNotice": "[~Clôûd ÂÎ stâtûs îs {state} (môdé: {mode}, prôpâgâtîôn: {latencyMs} ms). Pâpér mâtchîng ând léâdérbôârds rémâîn ôpérâtîônâl. ~~~ Éxpândéd Âssértîvé Âlért Bânnér Mêssâgé Strîng]",
    "hitl.queueHeading": "[~Pré-Réspônsé HÎTL Âpprôvâl Qûéûé (30-dây snîppét TTL) ~~~ Éxpândéd Qûéûé Héâdîng]",
    "hitl.rationaleLabel": "[~Môdérâtôr Décîsîôn Râtîônâlé ~~~ Éxpândéd]",
    "hitl.approveButton": "[~Âpprôvé Réléâsé ~~~ Éxpândéd]",
    "hitl.rejectButton": "[~Réjéct (Stâtîc Hînt Ônly) ~~~ Éxpândéd]",
    "hitl.decisionApplied": "[~HÎTL tîckét {hitlId} ûpdâtéd tô {decision} (vérsîôn {version}). ~~~ Éxpândéd Âûdît Cônfîrmâtîôn]",
    "errors.invalidTicker": "[~Învâlîd synthétîc tîckér; âllôwéd symbôls âré VRTX-SIM, SOLR-SIM, ând ACME. ~~~ Éxpândéd Vâlîdâtîôn Érrôr Mêssâgé Strîng]",
    "errors.invalidQty": "[~Ôrdér qûântîty mûst bé ân întégér bétwéén 1 ând 100000. ~~~ Éxpândéd Qûântîty Érrôr Strîng]",
    "errors.invalidPrice": "[~Lîmît prîcé mûst bé â pôsîtîvé bâsîs-pôînt întégér. ~~~ Éxpândéd Prîcé Érrôr Strîng]",
    "errors.idempotencyConflict": "[~Îdémpôténcy cônflîct (409): pâylôâd dôés nôt mâtch ôrîgînâl ôrdér fôr thîs kéy. ~~~ Éxpândéd Cônflîct Érrôr Mêssâgé]",
    "errors.emptyPrompt": "[~Éntér â tôkénîzéd édûcâtîônâl qûéstîôn béfôré âskîng thé ÂÎ Côâch. ~~~ Éxpândéd Vâlîdâtîôn Érrôr Strîng]",
    "errors.emptyRationale": "[~Prôvîdé â môdérâtôr râtîônâlé (<= 1,000 chârâctérs) fôr thé âûdît lôg. ~~~ Éxpândéd Vâlîdâtîôn Érrôr Strîng]"
  }
};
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
    return template.replace(/\{([a-zA-Z0-9_]+)\}/g, function (_, name) {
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
    var approxTokens = Math.min(1500, Math.max(8, prompt.split(/\s+/).length * 2));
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
