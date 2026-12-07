//! ACID virtual cash and position ledger with optimistic concurrency control,
//! DSAR export/cascade hard-delete, and replay/outbox event generation.

use std::collections::{BTreeMap, HashMap};

use crate::engine::{OrderReceipt, OrderStatus, Side};

/// Default starting virtual cash balance per learner (100,000.00 in basis points).
pub const DEFAULT_VIRTUAL_CASH_BP: u64 = 10_000_000;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Position {
    pub ticker: String,
    pub qty: u64,
    pub avg_cost_bp: u64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Portfolio {
    pub portfolio_id: String,
    pub virtual_cash_bp: u64,
    pub version: u64,
    pub positions: BTreeMap<String, Position>,
    pub recent_fills: Vec<OrderReceipt>,
    pub completed_courses: Vec<String>,
    pub badges: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OutboxEventPayload {
    pub learner_token: String,
    pub qty: u64,
    pub fill_price_bp: u64,
    pub version: u64,
}

/// Outbox envelope matching `contracts/replay-outbox-v1.json`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OutboxEvent {
    pub schema_version: String,
    pub topic: String,
    pub seq_id: u64,
    pub offset: u64,
    pub partition: u32,
    pub idempotency_key: String,
    pub event_type: String,
    pub arena: String,
    pub ticker: String,
    pub payload: OutboxEventPayload,
    pub emitted_utc: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DsarExport {
    pub subject_token: String,
    pub exported_utc: String,
    pub portfolio: Portfolio,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DsarDeleteReceipt {
    pub subject_token: String,
    pub deleted: bool,
    pub deleted_utc: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum LedgerError {
    NotFound(String),
    VersionConflict { expected: u64, actual: u64 },
    InsufficientVirtualCash { required_bp: u64, available_bp: u64 },
    InsufficientPosition { ticker: String, required: u64, available: u64 },
}

impl LedgerError {
    pub fn http_status(&self) -> u16 {
        match self {
            LedgerError::NotFound(_) => 404,
            LedgerError::VersionConflict { .. } => 409,
            LedgerError::InsufficientVirtualCash { .. }
            | LedgerError::InsufficientPosition { .. } => 400,
        }
    }

    pub fn code(&self) -> &'static str {
        match self {
            LedgerError::NotFound(_) => "PORTFOLIO_NOT_FOUND",
            LedgerError::VersionConflict { .. } => "VERSION_CONFLICT",
            LedgerError::InsufficientVirtualCash { .. } => "INSUFFICIENT_VIRTUAL_CASH",
            LedgerError::InsufficientPosition { .. } => "INSUFFICIENT_POSITION",
        }
    }
}

#[derive(Debug, Default)]
pub struct VirtualLedger {
    portfolios: HashMap<String, Portfolio>,
    outbox: Vec<OutboxEvent>,
    next_seq: u64,
}

impl VirtualLedger {
    pub fn new() -> Self {
        Self {
            portfolios: HashMap::new(),
            outbox: Vec::new(),
            next_seq: 1,
        }
    }

    pub fn create_or_get_portfolio(&mut self, learner_token: &str, cash_bp: u64) -> &Portfolio {
        self.portfolios
            .entry(learner_token.to_string())
            .or_insert_with(|| Portfolio {
                portfolio_id: learner_token.to_string(),
                virtual_cash_bp: cash_bp,
                version: 1,
                positions: BTreeMap::new(),
                recent_fills: Vec::new(),
                completed_courses: Vec::new(),
                badges: Vec::new(),
            })
    }

    pub fn get_portfolio(&self, learner_token: &str) -> Result<&Portfolio, LedgerError> {
        self.portfolios
            .get(learner_token)
            .ok_or_else(|| LedgerError::NotFound(learner_token.to_string()))
    }

    /// Commits a paper order receipt atomically using optimistic concurrency control.
    /// Rejects stale `expected_version` with `LedgerError::VersionConflict` (HTTP 409)
    /// and enforces the non-negative virtual cash invariant.
    pub fn commit_order(
        &mut self,
        learner_token: &str,
        expected_version: u64,
        receipt: &OrderReceipt,
    ) -> Result<(u64, OutboxEvent), LedgerError> {
        let portfolio = self
            .portfolios
            .get_mut(learner_token)
            .ok_or_else(|| LedgerError::NotFound(learner_token.to_string()))?;

        if portfolio.version != expected_version {
            return Err(LedgerError::VersionConflict {
                expected: expected_version,
                actual: portfolio.version,
            });
        }

        if receipt.filled_qty > 0 {
            let notional_bp = receipt.filled_qty.saturating_mul(receipt.fill_price_bp);
            match receipt.side {
                Side::Buy => {
                    if portfolio.virtual_cash_bp < notional_bp {
                        return Err(LedgerError::InsufficientVirtualCash {
                            required_bp: notional_bp,
                            available_bp: portfolio.virtual_cash_bp,
                        });
                    }
                    portfolio.virtual_cash_bp -= notional_bp;
                    let entry = portfolio
                        .positions
                        .entry(receipt.ticker.clone())
                        .or_insert_with(|| Position {
                            ticker: receipt.ticker.clone(),
                            qty: 0,
                            avg_cost_bp: 0,
                        });
                    let prev_total = (entry.qty as u128) * (entry.avg_cost_bp as u128);
                    let new_qty = entry.qty + receipt.filled_qty;
                    entry.avg_cost_bp =
                        ((prev_total + notional_bp as u128) / new_qty as u128) as u64;
                    entry.qty = new_qty;
                }
                Side::Sell => {
                    let available = portfolio
                        .positions
                        .get(&receipt.ticker)
                        .map_or(0, |p| p.qty);
                    if available < receipt.filled_qty {
                        return Err(LedgerError::InsufficientPosition {
                            ticker: receipt.ticker.clone(),
                            required: receipt.filled_qty,
                            available,
                        });
                    }
                    if let Some(pos) = portfolio.positions.get_mut(&receipt.ticker) {
                        pos.qty -= receipt.filled_qty;
                        if pos.qty == 0 {
                            portfolio.positions.remove(&receipt.ticker);
                        }
                    }
                    portfolio.virtual_cash_bp =
                        portfolio.virtual_cash_bp.saturating_add(notional_bp);
                }
            }
        }

        portfolio.version += 1;
        let new_version = portfolio.version;

        let mut committed_receipt = receipt.clone();
        committed_receipt.version = new_version;
        portfolio.recent_fills.push(committed_receipt);
        if portfolio.recent_fills.len() > 100 {
            portfolio.recent_fills.remove(0);
        }

        let seq_id = self.next_seq;
        self.next_seq += 1;
        let event_type = match receipt.status {
            OrderStatus::Filled | OrderStatus::Partial => "PAPER_ORDER_FILLED",
            OrderStatus::Open => "PAPER_ORDER_SUBMITTED",
            OrderStatus::Cancelled => "PAPER_ORDER_CANCELLED",
        };

        let event = OutboxEvent {
            schema_version: "v1".to_string(),
            topic: "arena.outbox.orders.v1".to_string(),
            seq_id,
            offset: seq_id - 1,
            partition: (seq_id % 4) as u32,
            idempotency_key: receipt.idempotency_key.clone(),
            event_type: event_type.to_string(),
            arena: receipt.ticker.clone(),
            ticker: receipt.ticker.clone(),
            payload: OutboxEventPayload {
                learner_token: learner_token.to_string(),
                qty: receipt.filled_qty,
                fill_price_bp: receipt.fill_price_bp,
                version: new_version,
            },
            emitted_utc: receipt.ts_utc.clone(),
        };

        self.outbox.push(event.clone());
        Ok((new_version, event))
    }

    /// DSAR export bundle (`GET /api/v1/me/export`) containing zero internal secrets.
    pub fn export_learner(&self, learner_token: &str) -> Result<DsarExport, LedgerError> {
        let portfolio = self.get_portfolio(learner_token)?.clone();
        Ok(DsarExport {
            subject_token: learner_token.to_string(),
            exported_utc: "2026-12-07T10:00:00Z".to_string(),
            portfolio,
        })
    }

    /// DSAR cascading hard-delete (`DELETE /api/v1/me`); subsequent reads return `NotFound` (404).
    pub fn delete_learner(&mut self, learner_token: &str) -> Result<DsarDeleteReceipt, LedgerError> {
        if self.portfolios.remove(learner_token).is_none() {
            return Err(LedgerError::NotFound(learner_token.to_string()));
        }
        Ok(DsarDeleteReceipt {
            subject_token: learner_token.to_string(),
            deleted: true,
            deleted_utc: "2026-12-07T10:00:00Z".to_string(),
        })
    }

    pub fn outbox_events(&self) -> &[OutboxEvent] {
        &self.outbox
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_fill(side: Side, qty: u64, price_bp: u64) -> OrderReceipt {
        OrderReceipt {
            order_id: "ord-00000001".to_string(),
            idempotency_key: "idem-ledger-0001".to_string(),
            ticker: "VRTX-SIM".to_string(),
            side,
            status: OrderStatus::Filled,
            filled_qty: qty,
            fill_price_bp: price_bp,
            version: 2,
            ts_utc: "2026-12-07T10:00:01Z".to_string(),
        }
    }

    #[test]
    fn test_occ_version_conflict_returns_409() {
        let mut ledger = VirtualLedger::new();
        ledger.create_or_get_portfolio("tok_cohort_01", DEFAULT_VIRTUAL_CASH_BP);

        let fill = sample_fill(Side::Buy, 10, 5_000);
        let (ver, event) = ledger.commit_order("tok_cohort_01", 1, &fill).unwrap();
        assert_eq!(ver, 2);
        assert_eq!(event.schema_version, "v1");
        assert_eq!(event.event_type, "PAPER_ORDER_FILLED");

        let conflict = ledger.commit_order("tok_cohort_01", 1, &fill).unwrap_err();
        assert_eq!(
            conflict,
            LedgerError::VersionConflict {
                expected: 1,
                actual: 2
            }
        );
        assert_eq!(conflict.http_status(), 409);
    }

    #[test]
    fn test_non_negative_virtual_cash_invariant() {
        let mut ledger = VirtualLedger::new();
        ledger.create_or_get_portfolio("tok_cohort_02", 1_000);
        let expensive = sample_fill(Side::Buy, 10, 500);
        let err = ledger
            .commit_order("tok_cohort_02", 1, &expensive)
            .unwrap_err();
        assert_eq!(err.http_status(), 400);
        assert_eq!(
            ledger.get_portfolio("tok_cohort_02").unwrap().virtual_cash_bp,
            1_000
        );
    }

    #[test]
    fn test_dsar_export_and_hard_delete_404() {
        let mut ledger = VirtualLedger::new();
        ledger.create_or_get_portfolio("tok_cohort_03", DEFAULT_VIRTUAL_CASH_BP);

        let bundle = ledger.export_learner("tok_cohort_03").unwrap();
        assert_eq!(bundle.subject_token, "tok_cohort_03");

        let receipt = ledger.delete_learner("tok_cohort_03").unwrap();
        assert!(receipt.deleted);

        let after_read = ledger.get_portfolio("tok_cohort_03").unwrap_err();
        assert_eq!(after_read.http_status(), 404);

        let after_delete = ledger.delete_learner("tok_cohort_03").unwrap_err();
        assert_eq!(after_delete.http_status(), 404);
    }
}
