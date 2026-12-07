//! Deterministic virtual paper limit-order matching engine library.
//!
//! Operates strictly on synthetic arena tickers (`VRTX-SIM`, `SOLR-SIM`, `ACME`)
//! with virtual cash accounting, idempotent payload hashing, and zero real-money custody.

pub mod engine;
pub mod http;
pub mod ledger;
pub mod sha256;
