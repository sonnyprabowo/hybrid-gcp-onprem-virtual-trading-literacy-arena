//! Deterministic price-time priority limit-order matching engine for synthetic tickers.

use std::cmp::Reverse;
use std::collections::{BTreeMap, HashMap};

use crate::sha256;

/// Maximum permitted HTTP payload size in bytes (64 KiB).
pub const MAX_REQUEST_BYTES: usize = 65_536;

/// Maximum order quantity per simulated paper order.
pub const MAX_QTY: u64 = 100_000;

/// Maximum limit price in basis points.
pub const MAX_PRICE_BP: u64 = 100_000_000;

/// Synthetic ticker allowlist; real exchange instruments are rejected.
pub const ALLOWED_TICKERS: [&str; 3] = ["VRTX-SIM", "SOLR-SIM", "ACME"];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Side {
    Buy,
    Sell,
}

impl Side {
    pub fn as_str(self) -> &'static str {
        match self {
            Side::Buy => "BUY",
            Side::Sell => "SELL",
        }
    }

    pub fn parse(raw: &str) -> Option<Self> {
        match raw {
            "BUY" => Some(Side::Buy),
            "SELL" => Some(Side::Sell),
            _ => None,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OrderStatus {
    Open,
    Filled,
    Partial,
    Cancelled,
}

impl OrderStatus {
    pub fn as_str(self) -> &'static str {
        match self {
            OrderStatus::Open => "OPEN",
            OrderStatus::Filled => "FILLED",
            OrderStatus::Partial => "PARTIAL",
            OrderStatus::Cancelled => "CANCELLED",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OrderRequest {
    pub learner_token: String,
    pub idempotency_key: String,
    pub ticker: String,
    pub side: Side,
    pub qty: u64,
    pub limit_price_bp: u64,
    pub version: u64,
    pub raw_payload_bytes: usize,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OrderReceipt {
    pub order_id: String,
    pub idempotency_key: String,
    pub ticker: String,
    pub side: Side,
    pub status: OrderStatus,
    pub filled_qty: u64,
    pub fill_price_bp: u64,
    pub version: u64,
    pub ts_utc: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum EngineError {
    PayloadTooLarge { actual: usize, max: usize },
    MissingIdempotencyKey,
    InvalidTicker(String),
    InvalidBounds(String),
    IdempotencyConflict,
    OrderNotFound(String),
}

impl EngineError {
    pub fn http_status(&self) -> u16 {
        match self {
            EngineError::PayloadTooLarge { .. } => 413,
            EngineError::MissingIdempotencyKey
            | EngineError::InvalidTicker(_)
            | EngineError::InvalidBounds(_) => 400,
            EngineError::IdempotencyConflict => 409,
            EngineError::OrderNotFound(_) => 404,
        }
    }

    pub fn code(&self) -> &'static str {
        match self {
            EngineError::PayloadTooLarge { .. } => "PAYLOAD_TOO_LARGE",
            EngineError::MissingIdempotencyKey => "MISSING_IDEMPOTENCY_KEY",
            EngineError::InvalidTicker(_) => "INVALID_TICKER",
            EngineError::InvalidBounds(_) => "INVALID_BOUNDS",
            EngineError::IdempotencyConflict => "IDEMPOTENCY_CONFLICT",
            EngineError::OrderNotFound(_) => "ORDER_NOT_FOUND",
        }
    }
}

#[derive(Debug, Clone)]
struct RestingOrder {
    order_id: String,
    side: Side,
    limit_price_bp: u64,
    remaining_qty: u64,
    seq: u64,
}

#[derive(Debug, Default)]
pub struct MatchingEngine {
    books: BTreeMap<String, Vec<RestingOrder>>,
    idempotency_store: HashMap<String, (String, OrderReceipt)>,
    next_seq: u64,
}

impl MatchingEngine {
    pub fn new() -> Self {
        let mut books = BTreeMap::new();
        for ticker in ALLOWED_TICKERS {
            books.insert(ticker.to_string(), Vec::new());
        }
        Self {
            books,
            idempotency_store: HashMap::new(),
            next_seq: 1,
        }
    }

    fn canonical_payload_hash(req: &OrderRequest) -> String {
        let canonical = format!(
            "{}|{}|{}|{}|{}|{}",
            req.learner_token,
            req.ticker,
            req.side.as_str(),
            req.qty,
            req.limit_price_bp,
            req.version
        );
        sha256::digest_hex(canonical.as_bytes())
    }

    /// Submits a simulated limit order with deterministic price-time priority matching
    /// and SHA-256 payload-verified `Idempotency-Key` deduplication.
    pub fn submit_order(&mut self, req: &OrderRequest) -> Result<OrderReceipt, EngineError> {
        if req.raw_payload_bytes > MAX_REQUEST_BYTES {
            return Err(EngineError::PayloadTooLarge {
                actual: req.raw_payload_bytes,
                max: MAX_REQUEST_BYTES,
            });
        }
        if req.idempotency_key.len() < 8 || req.idempotency_key.len() > 128 {
            return Err(EngineError::MissingIdempotencyKey);
        }
        if !ALLOWED_TICKERS.contains(&req.ticker.as_str()) {
            return Err(EngineError::InvalidTicker(req.ticker.clone()));
        }
        if req.qty == 0 || req.qty > MAX_QTY {
            return Err(EngineError::InvalidBounds(format!(
                "qty must be between 1 and {MAX_QTY}"
            )));
        }
        if req.limit_price_bp == 0 || req.limit_price_bp > MAX_PRICE_BP {
            return Err(EngineError::InvalidBounds(format!(
                "limit_price_bp must be between 1 and {MAX_PRICE_BP}"
            )));
        }
        if req.version == 0 {
            return Err(EngineError::InvalidBounds(
                "version must be >= 1".to_string(),
            ));
        }

        let payload_hash = Self::canonical_payload_hash(req);
        if let Some((stored_hash, stored_receipt)) = self.idempotency_store.get(&req.idempotency_key)
        {
            if stored_hash == &payload_hash {
                return Ok(stored_receipt.clone());
            }
            return Err(EngineError::IdempotencyConflict);
        }

        let seq = self.next_seq;
        self.next_seq += 1;
        let order_id = format!("ord-{seq:08}");

        let book = self.books.entry(req.ticker.clone()).or_default();

        // Collect candidate resting indices ordered by strict price-time priority.
        let mut candidates: Vec<(usize, u64, u64)> = book
            .iter()
            .enumerate()
            .filter(|(_, resting)| {
                resting.remaining_qty > 0
                    && match req.side {
                        Side::Buy => {
                            resting.side == Side::Sell
                                && resting.limit_price_bp <= req.limit_price_bp
                        }
                        Side::Sell => {
                            resting.side == Side::Buy
                                && resting.limit_price_bp >= req.limit_price_bp
                        }
                    }
            })
            .map(|(idx, resting)| (idx, resting.limit_price_bp, resting.seq))
            .collect();

        match req.side {
            Side::Buy => candidates.sort_by_key(|&(_, price, s)| (price, s)),
            Side::Sell => candidates.sort_by_key(|&(_, price, s)| (Reverse(price), s)),
        }

        let mut remaining = req.qty;
        let mut filled_qty: u64 = 0;
        let mut notional_bp: u128 = 0;

        for (idx, maker_price, _) in candidates {
            if remaining == 0 {
                break;
            }
            let take = remaining.min(book[idx].remaining_qty);
            book[idx].remaining_qty -= take;
            remaining -= take;
            filled_qty += take;
            notional_bp += (take as u128) * (maker_price as u128);
        }

        book.retain(|resting| resting.remaining_qty > 0);

        if remaining > 0 {
            book.push(RestingOrder {
                order_id: order_id.clone(),
                side: req.side,
                limit_price_bp: req.limit_price_bp,
                remaining_qty: remaining,
                seq,
            });
        }

        let (status, fill_price_bp) = if filled_qty == 0 {
            (OrderStatus::Open, 0)
        } else if remaining == 0 {
            (OrderStatus::Filled, (notional_bp / filled_qty as u128) as u64)
        } else {
            (OrderStatus::Partial, (notional_bp / filled_qty as u128) as u64)
        };

        let receipt = OrderReceipt {
            order_id,
            idempotency_key: req.idempotency_key.clone(),
            ticker: req.ticker.clone(),
            side: req.side,
            status,
            filled_qty,
            fill_price_bp,
            version: req.version + 1,
            ts_utc: format!("2026-12-07T10:00:{:02}Z", seq % 60),
        };

        self.idempotency_store
            .insert(req.idempotency_key.clone(), (payload_hash, receipt.clone()));

        Ok(receipt)
    }

    /// Cancels an open resting order idempotently by order ID.
    pub fn cancel_order(
        &mut self,
        order_id: &str,
        idempotency_key: &str,
    ) -> Result<OrderReceipt, EngineError> {
        if idempotency_key.len() < 8 || idempotency_key.len() > 128 {
            return Err(EngineError::MissingIdempotencyKey);
        }
        let cancel_key = format!("cancel:{idempotency_key}");
        let payload_hash = sha256::digest_hex(format!("cancel|{order_id}").as_bytes());
        if let Some((stored_hash, stored_receipt)) = self.idempotency_store.get(&cancel_key) {
            if stored_hash == &payload_hash {
                return Ok(stored_receipt.clone());
            }
            return Err(EngineError::IdempotencyConflict);
        }

        for (ticker, book) in &mut self.books {
            if let Some(pos) = book.iter().position(|o| o.order_id == order_id) {
                let removed = book.remove(pos);
                let receipt = OrderReceipt {
                    order_id: removed.order_id,
                    idempotency_key: idempotency_key.to_string(),
                    ticker: ticker.clone(),
                    side: removed.side,
                    status: OrderStatus::Cancelled,
                    filled_qty: 0,
                    fill_price_bp: 0,
                    version: 1,
                    ts_utc: "2026-12-07T10:00:00Z".to_string(),
                };
                self.idempotency_store
                    .insert(cancel_key, (payload_hash, receipt.clone()));
                return Ok(receipt);
            }
        }

        Err(EngineError::OrderNotFound(order_id.to_string()))
    }

    pub fn open_order_count(&self, ticker: &str) -> usize {
        self.books.get(ticker).map_or(0, Vec::len)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    fn sample_req(key: &str, ticker: &str, side: Side, qty: u64, price: u64) -> OrderRequest {
        OrderRequest {
            learner_token: "tok_learner_01".to_string(),
            idempotency_key: key.to_string(),
            ticker: ticker.to_string(),
            side,
            qty,
            limit_price_bp: price,
            version: 1,
            raw_payload_bytes: 128,
        }
    }

    #[test]
    fn test_price_time_priority_fill() {
        let mut engine = MatchingEngine::new();
        let sell_high = engine
            .submit_order(&sample_req("idem-sell-0001", "VRTX-SIM", Side::Sell, 10, 10_300))
            .unwrap();
        assert_eq!(sell_high.status, OrderStatus::Open);

        let sell_low = engine
            .submit_order(&sample_req("idem-sell-0002", "VRTX-SIM", Side::Sell, 10, 10_200))
            .unwrap();
        assert_eq!(sell_low.status, OrderStatus::Open);

        let buy = engine
            .submit_order(&sample_req("idem-buy-0001", "VRTX-SIM", Side::Buy, 10, 10_350))
            .unwrap();
        assert_eq!(buy.status, OrderStatus::Filled);
        assert_eq!(buy.filled_qty, 10);
        assert_eq!(buy.fill_price_bp, 10_200);
        assert_eq!(engine.open_order_count("VRTX-SIM"), 1);
    }

    #[test]
    fn test_idempotency_replay_and_409_conflict() {
        let mut engine = MatchingEngine::new();
        let req = sample_req("idem-replay-0001", "SOLR-SIM", Side::Buy, 5, 5_400);
        let first = engine.submit_order(&req).unwrap();
        let replay = engine.submit_order(&req).unwrap();
        assert_eq!(first, replay);

        let mut mutated = req;
        mutated.qty = 9;
        let err = engine.submit_order(&mutated).unwrap_err();
        assert_eq!(err, EngineError::IdempotencyConflict);
        assert_eq!(err.http_status(), 409);
    }

    #[test]
    fn test_rejects_oversized_payload_and_unknown_ticker() {
        let mut engine = MatchingEngine::new();
        let mut oversized = sample_req("idem-big-0001", "ACME", Side::Buy, 1, 1_000);
        oversized.raw_payload_bytes = MAX_REQUEST_BYTES + 1;
        let err = engine.submit_order(&oversized).unwrap_err();
        assert_eq!(err.http_status(), 413);

        let bad_ticker = sample_req("idem-bad-0001", "REAL-STK", Side::Buy, 1, 1_000);
        let err = engine.submit_order(&bad_ticker).unwrap_err();
        assert_eq!(err.http_status(), 400);
    }

    #[test]
    fn test_p95_latency_under_200ms_across_1000_fills() {
        let mut engine = MatchingEngine::new();
        let mut latencies_us = Vec::with_capacity(1_000);

        for i in 0..1_000u64 {
            let sell_key = format!("idem-bench-s-{i:06}");
            let buy_key = format!("idem-bench-b-{i:06}");
            let ticker = ALLOWED_TICKERS[(i as usize) % ALLOWED_TICKERS.len()];

            engine
                .submit_order(&sample_req(&sell_key, ticker, Side::Sell, 5, 10_000))
                .unwrap();

            let start = Instant::now();
            let fill = engine
                .submit_order(&sample_req(&buy_key, ticker, Side::Buy, 5, 10_000))
                .unwrap();
            let elapsed_us = start.elapsed().as_micros() as u64;
            assert_eq!(fill.status, OrderStatus::Filled);
            latencies_us.push(elapsed_us);
        }

        latencies_us.sort_unstable();
        let p95_us = latencies_us[949];
        assert!(
            p95_us < 200_000,
            "p95 latency {p95_us} us exceeded 200 ms ceiling"
        );
    }
}
