//! Binary entrypoint for the paper-matching-engine HTTP/1.1 service.

use std::env;
use std::sync::{Arc, Mutex};

use paper_matching_engine::http::{serve, AppState};

fn main() -> std::io::Result<()> {
    let bind_addr = env::var("BIND_ADDR").unwrap_or_else(|_| "0.0.0.0:8080".to_string());
    let region = env::var("ARENA_REGION").unwrap_or_else(|_| "us-central1".to_string());

    eprintln!(
        "{{\"event\":\"service_start\",\"service\":\"paper-matching-engine\",\"region\":\"{}\",\"bind_addr\":\"{}\"}}",
        region, bind_addr
    );

    let state = Arc::new(Mutex::new(AppState::new(region)));
    serve(&bind_addr, state)
}
