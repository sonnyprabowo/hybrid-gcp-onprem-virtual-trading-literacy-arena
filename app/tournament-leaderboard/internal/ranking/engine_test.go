package ranking

import (
	"errors"
	"testing"
	"time"
)

func TestSortedSetDeterministicTieBreakers(t *testing.T) {
	eng := NewEngine("us-central1")
	eng.UpsertStanding("cohort-alpha", "tok_c", 500, 2000)
	eng.UpsertStanding("cohort-alpha", "tok_b", 500, 1000)
	eng.UpsertStanding("cohort-alpha", "tok_a", 500, 1000)
	eng.UpsertStanding("cohort-alpha", "tok_top", 900, 5000)

	resp, err := eng.GetLeaderboard("cohort-alpha", 10)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if len(resp.Entries) != 4 {
		t.Fatalf("expected 4 entries, got %d", len(resp.Entries))
	}

	wantOrder := []string{"tok_top", "tok_a", "tok_b", "tok_c"}
	for idx, want := range wantOrder {
		if resp.Entries[idx].OpaqueLearnerToken != want {
			t.Fatalf("rank %d: want %s, got %s", idx+1, want, resp.Entries[idx].OpaqueLearnerToken)
		}
		if resp.Entries[idx].Rank != idx+1 {
			t.Fatalf("expected rank %d, got %d", idx+1, resp.Entries[idx].Rank)
		}
	}
}

func TestPaginationLimitBounds(t *testing.T) {
	eng := NewEngine("us-central1")
	for i := 0; i < 105; i++ {
		eng.UpsertStanding("cohort-limit", "tok_"+string(rune('a'+i%26))+string(rune('0'+i/26)), int64(i), int64(i))
	}

	resp, err := eng.GetLeaderboard("cohort-limit", 100)
	if err != nil {
		t.Fatalf("limit=100 should succeed: %v", err)
	}
	if len(resp.Entries) != 100 {
		t.Fatalf("expected 100 entries, got %d", len(resp.Entries))
	}

	for _, invalid := range []int{-5, 0, 101, 500} {
		if _, err := eng.GetLeaderboard("cohort-limit", invalid); !errors.Is(err, ErrInvalidLimit) {
			t.Fatalf("limit=%d: expected ErrInvalidLimit, got %v", invalid, err)
		}
	}
}

func TestOutboxIdempotencyAndRedisFlushRecovery(t *testing.T) {
	eng := NewEngine("us-central1")
	events := []OutboxEvent{
		{
			SchemaVersion:  "v1",
			Topic:          "arena.outbox.orders.v1",
			Cohort:         "cohort-replay",
			SeqID:          1,
			Offset:         10,
			Partition:      0,
			IdempotencyKey: "idem-key-0001",
			EventType:      "PAPER_ORDER_FILLED",
			Arena:          "VRTX-SIM",
			Ticker:         "VRTX-SIM",
			Payload:        OutboxPayload{LearnerToken: "tok_one", Qty: 10, FillPriceBP: 10000, PnlDeltaBP: 300, Version: 1},
			EmittedUTC:     "2026-12-07T10:00:00Z",
		},
		{
			SchemaVersion:  "v1",
			Topic:          "arena.outbox.orders.v1",
			Cohort:         "cohort-replay",
			SeqID:          2,
			Offset:         11,
			Partition:      0,
			IdempotencyKey: "idem-key-0002",
			EventType:      "PAPER_ORDER_FILLED",
			Arena:          "VRTX-SIM",
			Ticker:         "SOLR-SIM",
			Payload:        OutboxPayload{LearnerToken: "tok_two", Qty: 5, FillPriceBP: 5400, PnlDeltaBP: 450, Version: 1},
			EmittedUTC:     "2026-12-07T10:00:01Z",
		},
	}

	for _, ev := range events {
		res, err := eng.ApplyOutboxEvent(ev)
		if err != nil || !res.Applied {
			t.Fatalf("expected apply success, res=%+v err=%v", res, err)
		}
	}

	// Duplicate replay must not double-credit PnL.
	dupRes, err := eng.ApplyOutboxEvent(events[0])
	if err != nil || !dupRes.Duplicate || dupRes.Applied {
		t.Fatalf("expected idempotent duplicate, res=%+v err=%v", dupRes, err)
	}

	beforeFlush, err := eng.GetLeaderboard("cohort-replay", 10)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	// Simulate Redis flush and rebuild from authoritative ledger.
	eng.SimulateRedisFlush()
	emptyAfterFlush, _ := eng.GetLeaderboard("cohort-replay", 10)
	if len(emptyAfterFlush.Entries) != 0 {
		t.Fatalf("expected empty projection after flush")
	}

	replayed, lost := eng.RecoverFromLedger()
	if replayed != 2 || lost != 0 {
		t.Fatalf("expected 2 replayed and 0 lost offsets, got replayed=%d lost=%d", replayed, lost)
	}

	afterRecovery, _ := eng.GetLeaderboard("cohort-replay", 10)
	if len(afterRecovery.Entries) != len(beforeFlush.Entries) {
		t.Fatalf("parity mismatch: want %d entries, got %d", len(beforeFlush.Entries), len(afterRecovery.Entries))
	}
	for i := range beforeFlush.Entries {
		if beforeFlush.Entries[i] != afterRecovery.Entries[i] {
			t.Fatalf("parity mismatch at index %d: want %+v, got %+v", i, beforeFlush.Entries[i], afterRecovery.Entries[i])
		}
	}

	if off, ok := eng.TrackedOffset(0); !ok || off != 11 {
		t.Fatalf("expected tracked offset 11, got %d (ok=%v)", off, ok)
	}

	// Gap in offset must be detected and rejected.
	gapEv := events[1]
	gapEv.IdempotencyKey = "idem-key-0003-gap"
	gapEv.Offset = 15
	if _, err := eng.ApplyOutboxEvent(gapEv); !errors.Is(err, ErrOffsetGap) {
		t.Fatalf("expected ErrOffsetGap, got %v", err)
	}
	if eng.LostOffsets() != 3 {
		t.Fatalf("expected 3 lost offsets recorded, got %d", eng.LostOffsets())
	}
}

func TestStaleFallbackAndIsolatedRegionalReadiness(t *testing.T) {
	eng := NewEngine("us-central1")
	eng.UpsertStanding("cohort-stale", "tok_s1", 120, 100)

	asOf := time.Date(2026, 12, 7, 10, 30, 0, 0, time.UTC)
	eng.SetPSCDegraded(true, asOf)

	lb, err := eng.GetLeaderboard("cohort-stale", 10)
	if err != nil {
		t.Fatalf("unexpected error during stale fallback: %v", err)
	}
	if !lb.Stale || lb.StaleAsOf == nil || *lb.StaleAsOf != "2026-12-07T10:30:00Z" {
		t.Fatalf("expected stale=true and stale_as_of=2026-12-07T10:30:00Z, got stale=%v asOf=%v", lb.Stale, lb.StaleAsOf)
	}
	if len(lb.Entries) != 1 || lb.Entries[0].OpaqueLearnerToken != "tok_s1" {
		t.Fatalf("expected cached entries during stale fallback, got %+v", lb.Entries)
	}

	localStatus, localOK := eng.RegionalReadiness("us-central1")
	if !localOK || !localStatus.Degraded || localStatus.Status != "degraded_ready" {
		t.Fatalf("unexpected local readiness: %+v ok=%v", localStatus, localOK)
	}

	peerStatus, peerOK := eng.RegionalReadiness("us-east4")
	if !peerOK || peerStatus.Degraded || peerStatus.Status != "ready" {
		t.Fatalf("peer region readiness must remain isolated and healthy, got %+v ok=%v", peerStatus, peerOK)
	}
}

func TestValidatePSCEndpointAllowDeny(t *testing.T) {
	cases := []struct {
		name     string
		endpoint string
		mode     string
		wantOK   bool
	}{
		{name: "atlas_primary_psc_vip", endpoint: "10.74.240.10:27017", mode: "production", wantOK: true},
		{name: "confluent_primary_psc_vip", endpoint: "10.74.240.20:9092", mode: "production", wantOK: true},
		{name: "atlas_dr_psc_vip", endpoint: "10.75.240.10:27017", mode: "production", wantOK: true},
		{name: "confluent_dr_psc_vip", endpoint: "10.75.240.20", mode: "production", wantOK: true},
		{name: "offline_loopback_allowed", endpoint: "127.0.0.1:9092", mode: "offline", wantOK: true},
		{name: "offline_rfc1918_allowed", endpoint: "192.168.10.25:27017", mode: "offline", wantOK: true},
		{name: "production_loopback_denied", endpoint: "127.0.0.1:9092", mode: "production", wantOK: false},
		{name: "production_other_rfc1918_denied", endpoint: "10.74.64.99:9092", mode: "production", wantOK: false},
		{name: "public_ip_denied", endpoint: "8.8.8.8:27017", mode: "production", wantOK: false},
		{name: "public_rfc5737_ip_denied_even_offline", endpoint: "198.51.100.13:9092", mode: "offline", wantOK: false},
		{name: "wildcard_zero_ip_denied", endpoint: "0.0.0.0:9092", mode: "offline", wantOK: false},
		{name: "public_hostname_denied", endpoint: "cluster0.mongodb.net:27017", mode: "offline", wantOK: false},
		{name: "localhost_hostname_denied", endpoint: "localhost:9092", mode: "offline", wantOK: false},
		{name: "empty_endpoint_denied", endpoint: "", mode: "offline", wantOK: false},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			err := ValidatePSCEndpoint(tc.endpoint, tc.mode)
			if tc.wantOK && err != nil {
				t.Fatalf("expected valid endpoint %q (mode=%s), got error: %v", tc.endpoint, tc.mode, err)
			}
			if !tc.wantOK && err == nil {
				t.Fatalf("expected fail-closed rejection for %q (mode=%s)", tc.endpoint, tc.mode)
			}
		})
	}
}

func TestDSARDeleteLearnerAcrossCohorts(t *testing.T) {
	eng := NewEngine("us-central1")
	eng.UpsertStanding("cohort-1", "tok_erase", 100, 1)
	eng.UpsertStanding("cohort-2", "tok_erase", 200, 2)
	eng.UpsertStanding("cohort-2", "tok_keep", 150, 3)

	if deleted := eng.DeleteLearner("tok_erase"); !deleted {
		t.Fatalf("expected DeleteLearner to report true")
	}
	if deletedAgain := eng.DeleteLearner("tok_erase"); deletedAgain {
		t.Fatalf("expected idempotent second DeleteLearner to report false")
	}

	lb1, _ := eng.GetLeaderboard("cohort-1", 10)
	if len(lb1.Entries) != 0 {
		t.Fatalf("expected cohort-1 empty after delete, got %+v", lb1.Entries)
	}
	lb2, _ := eng.GetLeaderboard("cohort-2", 10)
	if len(lb2.Entries) != 1 || lb2.Entries[0].OpaqueLearnerToken != "tok_keep" {
		t.Fatalf("expected only tok_keep in cohort-2, got %+v", lb2.Entries)
	}
}
