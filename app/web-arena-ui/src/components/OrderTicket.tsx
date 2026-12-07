"use client";

import React, { useState } from "react";

export interface PositionItem {
  ticker: string;
  qty: number;
  avgCostBp: number;
  lastPriceBp: number;
}

export interface PaperOrder {
  orderId: string;
  idempotencyKey: string;
  ticker: string;
  side: "BUY" | "SELL";
  qty: number;
  limitPriceBp: number;
  status: "OPEN" | "FILLED" | "CANCELLED";
  version: number;
}

interface OrderTicketProps {
  t: (key: string, params?: Record<string, string | number>) => string;
  formatCurrencyBp: (bp: number) => string;
  virtualCashBp: number;
  scenarioMode: string;
  onScenarioChange: (mode: string) => void;
  positions: PositionItem[];
  orders: PaperOrder[];
  onSubmitOrder: (input: {
    ticker: string;
    side: "BUY" | "SELL";
    qty: number;
    limitPriceBp: number;
    idempotencyKey: string;
  }) => void;
  onCancelOrder: (orderId: string) => void;
}

const SYNTHETIC_TICKERS = ["VRTX-SIM", "SOLR-SIM", "ACME"] as const;

export function OrderTicket({
  t,
  formatCurrencyBp,
  virtualCashBp,
  scenarioMode,
  onScenarioChange,
  positions,
  orders,
  onSubmitOrder,
  onCancelOrder,
}: OrderTicketProps) {
  const [ticker, setTicker] = useState<string>("VRTX-SIM");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [qty, setQty] = useState<string>("10");
  const [limitPriceBp, setLimitPriceBp] = useState<string>("10250");
  const [idempotencyKey, setIdempotencyKey] = useState<string>("ord-vrtx-20261207-01");
  const [errorMessage, setErrorMessage] = useState<string>("");

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!SYNTHETIC_TICKERS.includes(ticker as (typeof SYNTHETIC_TICKERS)[number])) {
      setErrorMessage(t("errors.invalidTicker"));
      return;
    }
    const parsedQty = Number.parseInt(qty, 10);
    if (!Number.isInteger(parsedQty) || parsedQty < 1 || parsedQty > 100000) {
      setErrorMessage(t("errors.invalidQty"));
      return;
    }
    const parsedPrice = Number.parseInt(limitPriceBp, 10);
    if (!Number.isInteger(parsedPrice) || parsedPrice < 1) {
      setErrorMessage(t("errors.invalidPrice"));
      return;
    }
    setErrorMessage("");
    onSubmitOrder({
      ticker,
      side,
      qty: parsedQty,
      limitPriceBp: parsedPrice,
      idempotencyKey,
    });
  };

  return (
    <section aria-labelledby="trading-heading">
      <h2 id="trading-heading">{t("trading.heading")}</h2>
      <p>{t("trading.virtualCashLabel", { cash: formatCurrencyBp(virtualCashBp) })}</p>

      <div style={{ marginBottom: "0.75rem" }}>
        <label htmlFor="scenario-select">{t("trading.scenarioLabel")}</label>
        <select
          id="scenario-select"
          value={scenarioMode}
          onChange={(e) => onScenarioChange(e.target.value)}
        >
          <option value="LIVE_SIM">{t("trading.scenarioLive")}</option>
          <option value="1987_CRASH">{t("trading.scenario1987")}</option>
          <option value="2008_GFC">{t("trading.scenario2008")}</option>
          <option value="2020_VOL">{t("trading.scenario2020")}</option>
        </select>
      </div>

      <form onSubmit={handleSubmit} style={{ display: "grid", gap: "0.75rem", maxWidth: "560px" }}>
        <div>
          <label htmlFor="order-ticker">{t("trading.tickerLabel")}</label>
          <select id="order-ticker" value={ticker} onChange={(e) => setTicker(e.target.value)}>
            {SYNTHETIC_TICKERS.map((sym) => (
              <option key={sym} value={sym}>
                {sym}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="order-side">{t("trading.sideLabel")}</label>
          <select
            id="order-side"
            value={side}
            onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}
          >
            <option value="BUY">{t("trading.sideBuy")}</option>
            <option value="SELL">{t("trading.sideSell")}</option>
          </select>
        </div>

        <div>
          <label htmlFor="order-qty">{t("trading.qtyLabel")}</label>
          <input
            id="order-qty"
            type="number"
            min={1}
            max={100000}
            value={qty}
            onChange={(e) => setQty(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="order-limit-bp">{t("trading.limitPriceLabel")}</label>
          <input
            id="order-limit-bp"
            type="number"
            min={1}
            value={limitPriceBp}
            onChange={(e) => setLimitPriceBp(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="order-idempotency">{t("trading.idempotencyLabel")}</label>
          <input
            id="order-idempotency"
            type="text"
            minLength={8}
            maxLength={128}
            value={idempotencyKey}
            onChange={(e) => setIdempotencyKey(e.target.value)}
          />
        </div>

        {errorMessage ? (
          <div role="status" aria-live="polite">
            {errorMessage}
          </div>
        ) : null}

        <button type="submit">{t("trading.submitButton")}</button>
      </form>

      <h3>{t("trading.positionsHeading")}</h3>
      <table>
        <thead>
          <tr>
            <th scope="col">{t("trading.colTicker")}</th>
            <th scope="col">{t("trading.colQty")}</th>
            <th scope="col">{t("trading.colAvgCost")}</th>
            <th scope="col">{t("trading.colLastPrice")}</th>
          </tr>
        </thead>
        <tbody>
          {positions.map((pos) => (
            <tr key={pos.ticker}>
              <td>{pos.ticker}</td>
              <td>{pos.qty}</td>
              <td>{formatCurrencyBp(pos.avgCostBp)}</td>
              <td>{formatCurrencyBp(pos.lastPriceBp)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>{t("trading.fillsHeading")}</h3>
      <table>
        <thead>
          <tr>
            <th scope="col">{t("trading.colOrderId")}</th>
            <th scope="col">{t("trading.colTicker")}</th>
            <th scope="col">{t("trading.colSide")}</th>
            <th scope="col">{t("trading.colQty")}</th>
            <th scope="col">{t("trading.colStatus")}</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((ord) => (
            <tr key={ord.orderId}>
              <td>{ord.orderId}</td>
              <td>{ord.ticker}</td>
              <td>{ord.side}</td>
              <td>{ord.qty}</td>
              <td>
                {ord.status}{" "}
                {ord.status !== "CANCELLED" ? (
                  <button type="button" onClick={() => onCancelOrder(ord.orderId)}>
                    {t("trading.cancelButton")}
                  </button>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
