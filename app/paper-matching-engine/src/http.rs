//! Minimal zero-dependency HTTP/1.1 server for the paper matching engine.

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::{Arc, Mutex};

use crate::engine::{
    MatchingEngine, OrderReceipt, OrderRequest, Side, MAX_REQUEST_BYTES,
};
use crate::ledger::{Portfolio, VirtualLedger, DEFAULT_VIRTUAL_CASH_BP};

#[derive(Debug)]
pub struct AppState {
    pub region: String,
    pub ready: bool,
    pub degraded: bool,
    pub engine: MatchingEngine,
    pub ledger: VirtualLedger,
    pub replayed_keys: HashMap<String, OrderReceipt>,
}

impl AppState {
    pub fn new(region: impl Into<String>) -> Self {
        Self {
            region: region.into(),
            ready: true,
            degraded: false,
            engine: MatchingEngine::new(),
            ledger: VirtualLedger::new(),
            replayed_keys: HashMap::new(),
        }
    }
}

#[derive(Debug, Clone)]
pub struct HttpRequest {
    pub method: String,
    pub path: String,
    pub headers: HashMap<String, String>,
    pub body: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HttpResponse {
    pub status: u16,
    pub reason: &'static str,
    pub body: String,
}

impl HttpResponse {
    fn json(status: u16, reason: &'static str, body: String) -> Self {
        Self {
            status,
            reason,
            body,
        }
    }

    fn error(status: u16, reason: &'static str, code: &str, message: &str) -> Self {
        Self::json(
            status,
            reason,
            format!(
                "{{\"code\":\"{}\",\"message\":\"{}\"}}",
                escape_json(code),
                escape_json(message)
            ),
        )
    }
}

fn escape_json(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out
}

fn extract_json_string(body: &str, key: &str) -> Option<String> {
    let pattern = format!("\"{key}\"");
    let idx = body.find(&pattern)?;
    let rest = &body[idx + pattern.len()..];
    let colon = rest.find(':')?;
    let after_colon = rest[colon + 1..].trim_start();
    if !after_colon.starts_with('"') {
        return None;
    }
    let content = &after_colon[1..];
    let end = content.find('"')?;
    Some(content[..end].to_string())
}

fn extract_json_u64(body: &str, key: &str) -> Option<u64> {
    let pattern = format!("\"{key}\"");
    let idx = body.find(&pattern)?;
    let rest = &body[idx + pattern.len()..];
    let colon = rest.find(':')?;
    let after_colon = rest[colon + 1..].trim_start();
    let digits: String = after_colon
        .chars()
        .take_while(|c| c.is_ascii_digit())
        .collect();
    if digits.is_empty() {
        return None;
    }
    digits.parse::<u64>().ok()
}

fn format_receipt_json(r: &OrderReceipt) -> String {
    format!(
        "{{\"order_id\":\"{}\",\"idempotency_key\":\"{}\",\"ticker\":\"{}\",\"side\":\"{}\",\"status\":\"{}\",\"filled_qty\":{},\"fill_price_bp\":{},\"version\":{},\"ts_utc\":\"{}\"}}",
        escape_json(&r.order_id),
        escape_json(&r.idempotency_key),
        escape_json(&r.ticker),
        r.side.as_str(),
        r.status.as_str(),
        r.filled_qty,
        r.fill_price_bp,
        r.version,
        escape_json(&r.ts_utc)
    )
}

fn format_portfolio_json(p: &Portfolio, degraded: bool) -> String {
    let positions: Vec<String> = p
        .positions
        .values()
        .map(|pos| {
            format!(
                "{{\"ticker\":\"{}\",\"qty\":{},\"avg_cost_bp\":{}}}",
                escape_json(&pos.ticker),
                pos.qty,
                pos.avg_cost_bp
            )
        })
        .collect();
    let fills: Vec<String> = p.recent_fills.iter().map(format_receipt_json).collect();
    let stale_as_of = if degraded {
        "\"2026-12-07T10:00:00Z\""
    } else {
        "null"
    };
    format!(
        "{{\"portfolio_id\":\"{}\",\"virtual_cash_bp\":{},\"version\":{},\"positions\":[{}],\"recent_fills\":[{}],\"stale\":{},\"stale_as_of\":{}}}",
        escape_json(&p.portfolio_id),
        p.virtual_cash_bp,
        p.version,
        positions.join(","),
        fills.join(","),
        degraded,
        stale_as_of
    )
}

fn bearer_subject(headers: &HashMap<String, String>) -> Option<String> {
    let auth = headers.get("authorization")?;
    let token = auth.strip_prefix("Bearer ")?.trim();
    if token.is_empty() || token.len() > 64 {
        return None;
    }
    Some(token.to_string())
}

fn status_reason(status: u16) -> &'static str {
    match status {
        200 => "OK",
        201 => "Created",
        400 => "Bad Request",
        401 => "Unauthorized",
        403 => "Forbidden",
        404 => "Not Found",
        409 => "Conflict",
        413 => "Payload Too Large",
        503 => "Service Unavailable",
        _ => "Internal Server Error",
    }
}

/// Routes a single HTTP/1.1 request against the matching engine and virtual ledger.
pub fn handle_request(state: &mut AppState, req: &HttpRequest) -> HttpResponse {
    if req.body.len() > MAX_REQUEST_BYTES {
        return HttpResponse::error(
            413,
            "Payload Too Large",
            "PAYLOAD_TOO_LARGE",
            "request body exceeds 65536 byte ceiling",
        );
    }

    let path_only = req.path.split('?').next().unwrap_or(&req.path);

    if req.method == "GET" && path_only == "/api/v1/healthz" {
        return HttpResponse::json(
            200,
            "OK",
            "{\"status\":\"ok\",\"service\":\"paper-matching-engine\"}".to_string(),
        );
    }

    if req.method == "GET" && path_only == "/api/v1/readyz" {
        if !state.ready {
            return HttpResponse::error(
                503,
                "Service Unavailable",
                "REGION_UNREADY",
                "local region is draining",
            );
        }
        let status_label = if state.degraded {
            "degraded_ready"
        } else {
            "ready"
        };
        return HttpResponse::json(
            200,
            "OK",
            format!(
                "{{\"status\":\"{}\",\"region\":\"{}\",\"degraded\":{}}}",
                status_label,
                escape_json(&state.region),
                state.degraded
            ),
        );
    }

    let Some(subject) = bearer_subject(&req.headers) else {
        return HttpResponse::error(
            401,
            "Unauthorized",
            "UNAUTHORIZED",
            "missing or invalid bearer session token",
        );
    };

    if req.method == "POST" && path_only == "/api/v1/orders" {
        let idem_key = req
            .headers
            .get("idempotency-key")
            .cloned()
            .unwrap_or_default();
        let body_str = match std::str::from_utf8(&req.body) {
            Ok(s) => s,
            Err(_) => {
                return HttpResponse::error(
                    400,
                    "Bad Request",
                    "INVALID_UTF8",
                    "request body must be valid UTF-8 JSON",
                );
            }
        };

        let ticker = extract_json_string(body_str, "ticker").unwrap_or_default();
        let side_raw = extract_json_string(body_str, "side").unwrap_or_default();
        let Some(side) = Side::parse(&side_raw) else {
            return HttpResponse::error(
                400,
                "Bad Request",
                "INVALID_SIDE",
                "side must be BUY or SELL",
            );
        };
        let qty = extract_json_u64(body_str, "qty").unwrap_or(0);
        let limit_price_bp = extract_json_u64(body_str, "limit_price_bp").unwrap_or(0);
        let version = extract_json_u64(body_str, "version").unwrap_or(0);

        let order_req = OrderRequest {
            learner_token: subject.clone(),
            idempotency_key: idem_key.clone(),
            ticker,
            side,
            qty,
            limit_price_bp,
            version,
            raw_payload_bytes: req.body.len(),
        };

        let is_replay = state.replayed_keys.contains_key(&idem_key);
        if !is_replay {
            state
                .ledger
                .create_or_get_portfolio(&subject, DEFAULT_VIRTUAL_CASH_BP);
            if let Ok(portfolio) = state.ledger.get_portfolio(&subject) {
                if portfolio.version != version {
                    return HttpResponse::error(
                        409,
                        "Conflict",
                        "VERSION_CONFLICT",
                        "optimistic concurrency version mismatch",
                    );
                }
            }
        }

        return match state.engine.submit_order(&order_req) {
            Ok(mut receipt) => {
                if is_replay {
                    if let Some(cached) = state.replayed_keys.get(&idem_key) {
                        return HttpResponse::json(201, "Created", format_receipt_json(cached));
                    }
                }
                match state.ledger.commit_order(&subject, version, &receipt) {
                    Ok((new_ver, _event)) => {
                        receipt.version = new_ver;
                        state.replayed_keys.insert(idem_key, receipt.clone());
                        HttpResponse::json(201, "Created", format_receipt_json(&receipt))
                    }
                    Err(err) => {
                        let status = err.http_status();
                        HttpResponse::error(
                            status,
                            status_reason(status),
                            err.code(),
                            "ledger commit rejected",
                        )
                    }
                }
            }
            Err(err) => {
                let status = err.http_status();
                HttpResponse::error(
                    status,
                    status_reason(status),
                    err.code(),
                    "order validation or idempotency check failed",
                )
            }
        };
    }

    if req.method == "DELETE" && path_only.starts_with("/api/v1/orders/") {
        let order_id = &path_only["/api/v1/orders/".len()..];
        let idem_key = req
            .headers
            .get("idempotency-key")
            .cloned()
            .unwrap_or_default();
        return match state.engine.cancel_order(order_id, &idem_key) {
            Ok(receipt) => HttpResponse::json(200, "OK", format_receipt_json(&receipt)),
            Err(err) => {
                let status = err.http_status();
                HttpResponse::error(
                    status,
                    status_reason(status),
                    err.code(),
                    "cancel order failed",
                )
            }
        };
    }

    if req.method == "GET" && path_only.starts_with("/api/v1/portfolios/") {
        let portfolio_id = &path_only["/api/v1/portfolios/".len()..];
        if portfolio_id != subject {
            return HttpResponse::error(
                403,
                "Forbidden",
                "FORBIDDEN",
                "caller subject does not match portfolio owner",
            );
        }
        return match state.ledger.get_portfolio(portfolio_id) {
            Ok(p) => HttpResponse::json(200, "OK", format_portfolio_json(p, state.degraded)),
            Err(err) => {
                let status = err.http_status();
                HttpResponse::error(
                    status,
                    status_reason(status),
                    err.code(),
                    "portfolio not found",
                )
            }
        };
    }

    if req.method == "GET" && path_only == "/api/v1/me/export" {
        return match state.ledger.export_learner(&subject) {
            Ok(bundle) => {
                let portfolio_json = format_portfolio_json(&bundle.portfolio, state.degraded);
                let body = format!(
                    "{{\"subject_token\":\"{}\",\"exported_utc\":\"{}\",\"portfolio\":{},\"completed_courses\":[],\"badges\":[]}}",
                    escape_json(&bundle.subject_token),
                    escape_json(&bundle.exported_utc),
                    portfolio_json
                );
                HttpResponse::json(200, "OK", body)
            }
            Err(err) => {
                let status = err.http_status();
                HttpResponse::error(
                    status,
                    status_reason(status),
                    err.code(),
                    "learner record not found",
                )
            }
        };
    }

    if req.method == "DELETE" && path_only == "/api/v1/me" {
        return match state.ledger.delete_learner(&subject) {
            Ok(receipt) => {
                let body = format!(
                    "{{\"subject_token\":\"{}\",\"deleted\":{},\"deleted_utc\":\"{}\"}}",
                    escape_json(&receipt.subject_token),
                    receipt.deleted,
                    escape_json(&receipt.deleted_utc)
                );
                HttpResponse::json(200, "OK", body)
            }
            Err(err) => {
                let status = err.http_status();
                HttpResponse::error(
                    status,
                    status_reason(status),
                    err.code(),
                    "learner record already absent",
                )
            }
        };
    }

    HttpResponse::error(404, "Not Found", "NOT_FOUND", "route not found")
}

fn read_http_request(stream: &mut TcpStream) -> std::io::Result<Option<HttpRequest>> {
    let mut reader = BufReader::new(stream.try_clone()?);
    let mut request_line = String::new();
    let bytes_read = reader.read_line(&mut request_line)?;
    if bytes_read == 0 {
        return Ok(None);
    }
    let parts: Vec<&str> = request_line.split_whitespace().collect();
    if parts.len() < 2 {
        return Ok(None);
    }
    let method = parts[0].to_string();
    let path = parts[1].to_string();

    let mut headers = HashMap::new();
    let mut content_length: usize = 0;
    loop {
        let mut line = String::new();
        let n = reader.read_line(&mut line)?;
        if n == 0 || line == "\r\n" || line == "\n" {
            break;
        }
        if let Some((k, v)) = line.split_once(':') {
            let key = k.trim().to_ascii_lowercase();
            let val = v.trim().to_string();
            if key == "content-length" {
                content_length = val.parse::<usize>().unwrap_or(0);
            }
            headers.insert(key, val);
        }
    }

    let capped_len = content_length.min(MAX_REQUEST_BYTES + 1);
    let mut body = vec![0u8; capped_len];
    if capped_len > 0 {
        reader.read_exact(&mut body)?;
    }

    Ok(Some(HttpRequest {
        method,
        path,
        headers,
        body,
    }))
}

/// Runs the blocking HTTP/1.1 listener with zero-PII structured logging.
pub fn serve(bind_addr: &str, state: Arc<Mutex<AppState>>) -> std::io::Result<()> {
    let listener = TcpListener::bind(bind_addr)?;
    for incoming in listener.incoming() {
        let Ok(mut stream) = incoming else {
            continue;
        };
        let Ok(Some(req)) = read_http_request(&mut stream) else {
            continue;
        };
        let (resp, region) = match state.lock() {
            Ok(mut guard) => {
                let r = handle_request(&mut guard, &req);
                (r, guard.region.clone())
            }
            Err(_) => (
                HttpResponse::error(503, "Service Unavailable", "LOCK_POISONED", "state locked"),
                "unknown".to_string(),
            ),
        };

        eprintln!(
            "{{\"event\":\"http_request\",\"region\":\"{}\",\"method\":\"{}\",\"path\":\"{}\",\"status\":{}}}",
            escape_json(&region),
            escape_json(&req.method),
            escape_json(&req.path),
            resp.status
        );

        let raw_response = format!(
            "HTTP/1.1 {} {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
            resp.status,
            resp.reason,
            resp.body.len(),
            resp.body
        );
        let _ = stream.write_all(raw_response.as_bytes());
        let _ = stream.flush();
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn auth_headers(token: &str, idem_key: Option<&str>) -> HashMap<String, String> {
        let mut h = HashMap::new();
        h.insert("authorization".to_string(), format!("Bearer {token}"));
        if let Some(k) = idem_key {
            h.insert("idempotency-key".to_string(), k.to_string());
        }
        h
    }

    #[test]
    fn test_healthz_and_per_region_readyz() {
        let mut state = AppState::new("us-central1");
        let hz = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/healthz".to_string(),
                headers: HashMap::new(),
                body: Vec::new(),
            },
        );
        assert_eq!(hz.status, 200);
        assert!(hz.body.contains("paper-matching-engine"));

        let rz = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/readyz".to_string(),
                headers: HashMap::new(),
                body: Vec::new(),
            },
        );
        assert_eq!(rz.status, 200);
        assert!(rz.body.contains("us-central1"));

        state.ready = false;
        let unready = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/readyz".to_string(),
                headers: HashMap::new(),
                body: Vec::new(),
            },
        );
        assert_eq!(unready.status, 503);
    }

    #[test]
    fn test_order_submit_replay_409_and_oversized_413() {
        let mut state = AppState::new("us-central1");
        let payload = br#"{"ticker":"VRTX-SIM","side":"BUY","qty":5,"limit_price_bp":10250,"version":1}"#;

        let created = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_01", Some("idem-http-0001")),
                body: payload.to_vec(),
            },
        );
        assert_eq!(created.status, 201);

        let replay = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_01", Some("idem-http-0001")),
                body: payload.to_vec(),
            },
        );
        assert_eq!(replay.status, 201);
        assert_eq!(created.body, replay.body);

        let conflict = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_01", Some("idem-http-0001")),
                body: br#"{"ticker":"VRTX-SIM","side":"BUY","qty":9,"limit_price_bp":10250,"version":1}"#.to_vec(),
            },
        );
        assert_eq!(conflict.status, 409);

        let oversized = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_01", Some("idem-http-big1")),
                body: vec![b'a'; MAX_REQUEST_BYTES + 1],
            },
        );
        assert_eq!(oversized.status, 413);
    }

    #[test]
    fn test_occ_409_and_dsar_export_delete_404() {
        let mut state = AppState::new("us-central1");
        let first = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_02", Some("idem-occ-0001")),
                body: br#"{"ticker":"ACME","side":"BUY","qty":2,"limit_price_bp":5000,"version":1}"#.to_vec(),
            },
        );
        assert_eq!(first.status, 201);

        let stale_occ = handle_request(
            &mut state,
            &HttpRequest {
                method: "POST".to_string(),
                path: "/api/v1/orders".to_string(),
                headers: auth_headers("tok_user_02", Some("idem-occ-0002")),
                body: br#"{"ticker":"ACME","side":"BUY","qty":2,"limit_price_bp":5000,"version":1}"#.to_vec(),
            },
        );
        assert_eq!(stale_occ.status, 409);

        let forbidden = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/portfolios/tok_other_99".to_string(),
                headers: auth_headers("tok_user_02", None),
                body: Vec::new(),
            },
        );
        assert_eq!(forbidden.status, 403);

        let exported = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/me/export".to_string(),
                headers: auth_headers("tok_user_02", None),
                body: Vec::new(),
            },
        );
        assert_eq!(exported.status, 200);
        assert!(exported.body.contains("tok_user_02"));

        let deleted = handle_request(
            &mut state,
            &HttpRequest {
                method: "DELETE".to_string(),
                path: "/api/v1/me".to_string(),
                headers: auth_headers("tok_user_02", None),
                body: Vec::new(),
            },
        );
        assert_eq!(deleted.status, 200);

        let after_delete = handle_request(
            &mut state,
            &HttpRequest {
                method: "GET".to_string(),
                path: "/api/v1/portfolios/tok_user_02".to_string(),
                headers: auth_headers("tok_user_02", None),
                body: Vec::new(),
            },
        );
        assert_eq!(after_delete.status, 404);
    }
}
