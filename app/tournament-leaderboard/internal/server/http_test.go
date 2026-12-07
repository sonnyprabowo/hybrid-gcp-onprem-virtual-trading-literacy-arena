package server

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/example/virtual-trading-arena/tournament-leaderboard/internal/ranking"
)

func TestHTTPEndpointsAndBounds(t *testing.T) {
	eng := ranking.NewEngine("us-central1")
	h := NewHandler(eng)

	// Healthz
	req := httptest.NewRequest(http.MethodGet, "/api/v1/healthz", nil)
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("healthz want 200, got %d", rec.Code)
	}

	// Readyz local vs peer isolation during PSC degradation
	eng.SetPSCDegraded(true, time.Date(2026, 12, 7, 10, 45, 0, 0, time.UTC))

	reqLocal := httptest.NewRequest(http.MethodGet, "/api/v1/readyz", nil)
	recLocal := httptest.NewRecorder()
	h.ServeHTTP(recLocal, reqLocal)
	if recLocal.Code != http.StatusOK {
		t.Fatalf("local degraded readyz want 200, got %d", recLocal.Code)
	}
	var localReady ranking.ReadyStatus
	if err := json.Unmarshal(recLocal.Body.Bytes(), &localReady); err != nil {
		t.Fatalf("decode local readyz: %v", err)
	}
	if !localReady.Degraded || localReady.Status != "degraded_ready" {
		t.Fatalf("unexpected local ready status: %+v", localReady)
	}

	reqPeer := httptest.NewRequest(http.MethodGet, "/api/v1/readyz?region=us-east4", nil)
	recPeer := httptest.NewRecorder()
	h.ServeHTTP(recPeer, reqPeer)
	if recPeer.Code != http.StatusOK {
		t.Fatalf("peer readyz want 200, got %d", recPeer.Code)
	}
	var peerReady ranking.ReadyStatus
	if err := json.Unmarshal(recPeer.Body.Bytes(), &peerReady); err != nil {
		t.Fatalf("decode peer readyz: %v", err)
	}
	if peerReady.Degraded || peerReady.Status != "ready" {
		t.Fatalf("peer region must remain ready and isolated, got %+v", peerReady)
	}

	// Outbox POST and stale read
	ev := `{"schema_version":"v1","topic":"arena.outbox.orders.v1","cohort":"cohort-http","seq_id":1,"offset":0,"partition":0,"idempotency_key":"http-idem-1","event_type":"PAPER_ORDER_FILLED","arena":"VRTX-SIM","ticker":"VRTX-SIM","payload":{"learner_token":"tok_http_1","qty":5,"fill_price_bp":10000,"pnl_delta_bp":175,"version":1},"emitted_utc":"2026-12-07T10:45:00Z"}`
	reqOutbox := httptest.NewRequest(http.MethodPost, "/api/v1/internal/outbox", strings.NewReader(ev))
	recOutbox := httptest.NewRecorder()
	h.ServeHTTP(recOutbox, reqOutbox)
	if recOutbox.Code != http.StatusOK {
		t.Fatalf("outbox POST want 200, got %d body=%s", recOutbox.Code, recOutbox.Body.String())
	}

	reqLB := httptest.NewRequest(http.MethodGet, "/api/v1/leaderboards/cohort-http?limit=10", nil)
	recLB := httptest.NewRecorder()
	h.ServeHTTP(recLB, reqLB)
	if recLB.Code != http.StatusOK {
		t.Fatalf("leaderboard GET want 200, got %d", recLB.Code)
	}
	var lb ranking.LeaderboardResponse
	if err := json.Unmarshal(recLB.Body.Bytes(), &lb); err != nil {
		t.Fatalf("decode leaderboard: %v", err)
	}
	if !lb.Stale || lb.StaleAsOf == nil || len(lb.Entries) != 1 {
		t.Fatalf("expected stale leaderboard with 1 entry, got %+v", lb)
	}

	// Limit = 101 -> 400
	reqBadLimit := httptest.NewRequest(http.MethodGet, "/api/v1/leaderboards/cohort-http?limit=101", nil)
	recBadLimit := httptest.NewRecorder()
	h.ServeHTTP(recBadLimit, reqBadLimit)
	if recBadLimit.Code != http.StatusBadRequest {
		t.Fatalf("limit=101 want 400, got %d", recBadLimit.Code)
	}

	// Body > 64 KB -> 413
	huge := bytes.Repeat([]byte("a"), MaxBodyBytes+128)
	reqHuge := httptest.NewRequest(http.MethodPost, "/api/v1/internal/outbox", bytes.NewReader(huge))
	recHuge := httptest.NewRecorder()
	h.ServeHTTP(recHuge, reqHuge)
	if recHuge.Code != http.StatusRequestEntityTooLarge {
		t.Fatalf("oversized body want 413, got %d", recHuge.Code)
	}

	// DSAR DELETE /api/v1/me
	reqDel := httptest.NewRequest(http.MethodDelete, "/api/v1/me", nil)
	reqDel.Header.Set("X-Learner-Token", "tok_http_1")
	recDel := httptest.NewRecorder()
	h.ServeHTTP(recDel, reqDel)
	if recDel.Code != http.StatusOK {
		t.Fatalf("DSAR delete want 200, got %d", recDel.Code)
	}

	reqDelAgain := httptest.NewRequest(http.MethodDelete, "/api/v1/me", nil)
	reqDelAgain.Header.Set("Authorization", "Bearer tok_http_1")
	recDelAgain := httptest.NewRecorder()
	h.ServeHTTP(recDelAgain, reqDelAgain)
	if recDelAgain.Code != http.StatusNotFound {
		t.Fatalf("second DSAR delete want 404, got %d", recDelAgain.Code)
	}
}
