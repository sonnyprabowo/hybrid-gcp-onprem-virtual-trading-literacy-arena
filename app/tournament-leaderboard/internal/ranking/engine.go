package ranking

import (
	"errors"
	"fmt"
	"net"
	"net/netip"
	"sort"
	"strings"
	"sync"
	"time"
)

const (
	// MaxLeaderboardLimit enforces the bounded pagination ceiling.
	MaxLeaderboardLimit = 100
	// DefaultLeaderboardLimit is used when no explicit limit query parameter is provided.
	DefaultLeaderboardLimit = 25
)

var (
	// ErrInvalidLimit indicates limit <= 0 or limit > 100.
	ErrInvalidLimit = errors.New("limit must be between 1 and 100")
	// ErrInvalidEvent indicates a malformed outbox event payload.
	ErrInvalidEvent = errors.New("invalid outbox event")
	// ErrInvalidPSCEndpoint indicates a non-private or unapproved PSC endpoint.
	ErrInvalidPSCEndpoint = errors.New("endpoint fails private PSC VIP validation")
	// ErrOffsetGap indicates a lost or out-of-sequence outbox offset.
	ErrOffsetGap = errors.New("outbox offset gap detected")
)

var allowedPSCVIPs = map[string]struct{}{
	"10.74.240.10": {},
	"10.74.240.20": {},
	"10.75.240.10": {},
	"10.75.240.20": {},
}

// Standing represents a learner's deterministic ranking record within a cohort.
type Standing struct {
	LearnerToken  string
	PnlBP         int64
	UpdatedUnixNS int64
}

// LeaderboardEntry matches the OpenAPI LeaderboardEntry schema.
type LeaderboardEntry struct {
	Rank               int    `json:"rank"`
	OpaqueLearnerToken string `json:"opaque_learner_token"`
	PnlBP              int64  `json:"pnl_bp"`
}

// LeaderboardResponse matches the OpenAPI LeaderboardResponse schema.
type LeaderboardResponse struct {
	Cohort    string             `json:"cohort"`
	Entries   []LeaderboardEntry `json:"entries"`
	Stale     bool               `json:"stale"`
	StaleAsOf *string            `json:"stale_as_of"`
}

// ReadyStatus matches the OpenAPI ReadyStatus schema.
type ReadyStatus struct {
	Status   string `json:"status"`
	Region   string `json:"region"`
	Degraded bool   `json:"degraded"`
}

// OutboxPayload carries the learner order fill/reconciliation fields.
type OutboxPayload struct {
	LearnerToken string `json:"learner_token"`
	Qty          int64  `json:"qty"`
	FillPriceBP  int64  `json:"fill_price_bp"`
	PnlDeltaBP   int64  `json:"pnl_delta_bp,omitempty"`
	Cohort       string `json:"cohort,omitempty"`
	Version      int64  `json:"version"`
}

// OutboxEvent matches contracts/replay-outbox-v1.json plus cohort routing.
type OutboxEvent struct {
	SchemaVersion  string        `json:"schema_version"`
	Topic          string        `json:"topic"`
	Cohort         string        `json:"cohort,omitempty"`
	SeqID          int64         `json:"seq_id"`
	Offset         int64         `json:"offset"`
	Partition      int           `json:"partition"`
	IdempotencyKey string        `json:"idempotency_key"`
	EventType      string        `json:"event_type"`
	Arena          string        `json:"arena"`
	Ticker         string        `json:"ticker"`
	Payload        OutboxPayload `json:"payload"`
	EmittedUTC     string        `json:"emitted_utc"`
}

// ApplyResult summarizes an outbox event application.
type ApplyResult struct {
	Applied       bool   `json:"applied"`
	Duplicate     bool   `json:"duplicate"`
	Cohort        string `json:"cohort"`
	LearnerToken  string `json:"learner_token"`
	Partition     int    `json:"partition"`
	TrackedOffset int64  `json:"tracked_offset"`
	LostOffsets   int64  `json:"lost_offsets"`
}

// ValidatePSCEndpoint enforces strict private GCP PSC VIP allowlisting.
// In "offline" mode it also allows RFC1918 and loopback addresses for local-twin testing.
// Any public IP or public hostname fails closed.
func ValidatePSCEndpoint(endpoint string, mode string) error {
	trimmed := strings.TrimSpace(endpoint)
	if trimmed == "" {
		return fmt.Errorf("%w: empty endpoint", ErrInvalidPSCEndpoint)
	}

	host := trimmed
	if strings.Contains(trimmed, ":") {
		h, port, err := net.SplitHostPort(trimmed)
		if err != nil || h == "" || port == "" {
			return fmt.Errorf("%w: malformed host:port %q", ErrInvalidPSCEndpoint, endpoint)
		}
		host = h
	}

	addr, err := netip.ParseAddr(host)
	if err != nil {
		// Any hostname (including public DNS names or localhost string) fails closed.
		return fmt.Errorf("%w: non-IP hostname rejected %q", ErrInvalidPSCEndpoint, host)
	}
	addr = addr.Unmap()

	if _, ok := allowedPSCVIPs[addr.String()]; ok {
		return nil
	}

	if strings.EqualFold(strings.TrimSpace(mode), "offline") {
		if addr.IsLoopback() {
			return nil
		}
		if addr.Is4() && addr.IsPrivate() {
			return nil
		}
	}

	return fmt.Errorf("%w: %s is not an approved private PSC VIP", ErrInvalidPSCEndpoint, addr.String())
}

// Engine maintains regional sorted-set cohort rankings, outbox ledger parity, and stale fallback state.
type Engine struct {
	mu              sync.RWMutex
	localRegion     string
	cohorts         map[string]map[string]Standing
	ledger          []OutboxEvent
	seenIdempotency map[string]struct{}
	partitionOffset map[int]int64
	lostOffsets     int64
	deletedLearners map[string]struct{}
	pscDegraded     bool
	staleAsOf       *string
	localDraining   bool
	peerDraining    map[string]bool
	clockSeq        int64
}

// NewEngine constructs an isolated regional leaderboard engine.
func NewEngine(localRegion string) *Engine {
	if strings.TrimSpace(localRegion) == "" {
		localRegion = "us-central1"
	}
	return &Engine{
		localRegion:     localRegion,
		cohorts:         make(map[string]map[string]Standing),
		ledger:          make([]OutboxEvent, 0, 64),
		seenIdempotency: make(map[string]struct{}),
		partitionOffset: make(map[int]int64),
		deletedLearners: make(map[string]struct{}),
		peerDraining:    make(map[string]bool),
	}
}

// SetPSCDegraded toggles regional stale-cache fallback mode without affecting peer regions.
func (e *Engine) SetPSCDegraded(degraded bool, asOf time.Time) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.pscDegraded = degraded
	if degraded {
		if asOf.IsZero() {
			asOf = time.Now().UTC()
		}
		formatted := asOf.UTC().Format(time.RFC3339)
		e.staleAsOf = &formatted
	} else {
		e.staleAsOf = nil
	}
}

// SetRegionDraining controls whether a specific region reports 503 on readiness checks.
func (e *Engine) SetRegionDraining(region string, draining bool) {
	e.mu.Lock()
	defer e.mu.Unlock()
	if region == "" || region == e.localRegion {
		e.localDraining = draining
		return
	}
	e.peerDraining[region] = draining
}

// RegionalReadiness returns isolated readiness state for the requested region.
// Local PSC degradation never marks a peer region unready.
func (e *Engine) RegionalReadiness(region string) (ReadyStatus, bool) {
	e.mu.RLock()
	defer e.mu.RUnlock()

	target := strings.TrimSpace(region)
	if target == "" {
		target = e.localRegion
	}

	if target == e.localRegion {
		if e.localDraining {
			return ReadyStatus{
				Status:   "degraded_ready",
				Region:   target,
				Degraded: true,
			}, false
		}
		if e.pscDegraded {
			return ReadyStatus{
				Status:   "degraded_ready",
				Region:   target,
				Degraded: true,
			}, true
		}
		return ReadyStatus{
			Status:   "ready",
			Region:   target,
			Degraded: false,
		}, true
	}

	// Peer regions are strictly isolated from local PSC faults.
	if e.peerDraining[target] {
		return ReadyStatus{
			Status:   "degraded_ready",
			Region:   target,
			Degraded: true,
		}, false
	}
	return ReadyStatus{
		Status:   "ready",
		Region:   target,
		Degraded: false,
	}, true
}

// UpsertStanding updates a learner's standing directly in the active cohort sorted-set view.
func (e *Engine) UpsertStanding(cohort, learnerToken string, pnlBP, updatedUnixNS int64) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.upsertLocked(cohort, learnerToken, pnlBP, updatedUnixNS)
}

func (e *Engine) upsertLocked(cohort, learnerToken string, pnlBP, updatedUnixNS int64) {
	if _, deleted := e.deletedLearners[learnerToken]; deleted {
		return
	}
	cMap, ok := e.cohorts[cohort]
	if !ok {
		cMap = make(map[string]Standing)
		e.cohorts[cohort] = cMap
	}
	cur := cMap[learnerToken]
	cMap[learnerToken] = Standing{
		LearnerToken:  learnerToken,
		PnlBP:         cur.PnlBP + pnlBP,
		UpdatedUnixNS: updatedUnixNS,
	}
}

// ApplyOutboxEvent idempotently reconciles a Confluent outbox event with monotonic offset tracking.
func (e *Engine) ApplyOutboxEvent(ev OutboxEvent) (ApplyResult, error) {
	if strings.TrimSpace(ev.IdempotencyKey) == "" ||
		strings.TrimSpace(ev.Payload.LearnerToken) == "" ||
		ev.Offset < 0 ||
		ev.Partition < 0 {
		return ApplyResult{}, ErrInvalidEvent
	}

	e.mu.Lock()
	defer e.mu.Unlock()

	cohort := resolveCohort(ev)
	if _, seen := e.seenIdempotency[ev.IdempotencyKey]; seen {
		return ApplyResult{
			Applied:       false,
			Duplicate:     true,
			Cohort:        cohort,
			LearnerToken:  ev.Payload.LearnerToken,
			Partition:     ev.Partition,
			TrackedOffset: e.partitionOffset[ev.Partition],
			LostOffsets:   e.lostOffsets,
		}, nil
	}

	if lastOffset, exists := e.partitionOffset[ev.Partition]; exists {
		if ev.Offset <= lastOffset {
			return ApplyResult{
				Applied:       false,
				Duplicate:     true,
				Cohort:        cohort,
				LearnerToken:  ev.Payload.LearnerToken,
				Partition:     ev.Partition,
				TrackedOffset: lastOffset,
				LostOffsets:   e.lostOffsets,
			}, nil
		}
		if ev.Offset > lastOffset+1 {
			e.lostOffsets += ev.Offset - (lastOffset + 1)
			return ApplyResult{
				Applied:       false,
				Duplicate:     false,
				Cohort:        cohort,
				LearnerToken:  ev.Payload.LearnerToken,
				Partition:     ev.Partition,
				TrackedOffset: lastOffset,
				LostOffsets:   e.lostOffsets,
			}, fmt.Errorf("%w: partition=%d expected=%d got=%d", ErrOffsetGap, ev.Partition, lastOffset+1, ev.Offset)
		}
	}

	e.seenIdempotency[ev.IdempotencyKey] = struct{}{}
	e.partitionOffset[ev.Partition] = ev.Offset
	e.ledger = append(e.ledger, ev)

	// Clear any prior deleted marker if a brand-new event arrives? No, DSAR-erased learners stay erased
	// unless explicitly un-erased; deletedLearners guards stale replay resurrection.
	tsNS := e.resolveTimestampNSLocked(ev.EmittedUTC)
	pnlDelta := ev.Payload.PnlDeltaBP
	e.upsertLocked(cohort, ev.Payload.LearnerToken, pnlDelta, tsNS)

	return ApplyResult{
		Applied:       true,
		Duplicate:     false,
		Cohort:        cohort,
		LearnerToken:  ev.Payload.LearnerToken,
		Partition:     ev.Partition,
		TrackedOffset: ev.Offset,
		LostOffsets:   e.lostOffsets,
	}, nil
}

// SimulateRedisFlush clears the in-memory Redis sorted-set projection to test ledger recovery.
func (e *Engine) SimulateRedisFlush() {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.cohorts = make(map[string]map[string]Standing)
}

// RecoverFromLedger rebuilds exact cohort standings from the authoritative outbox ledger.
func (e *Engine) RecoverFromLedger() (int, int64) {
	e.mu.Lock()
	defer e.mu.Unlock()

	e.cohorts = make(map[string]map[string]Standing)
	e.clockSeq = 0
	for _, ev := range e.ledger {
		if _, deleted := e.deletedLearners[ev.Payload.LearnerToken]; deleted {
			continue
		}
		cohort := resolveCohort(ev)
		tsNS := e.resolveTimestampNSLocked(ev.EmittedUTC)
		e.upsertLocked(cohort, ev.Payload.LearnerToken, ev.Payload.PnlDeltaBP, tsNS)
	}
	return len(e.ledger), e.lostOffsets
}

// TrackedOffset returns the highest contiguous offset committed for a partition.
func (e *Engine) TrackedOffset(partition int) (int64, bool) {
	e.mu.RLock()
	defer e.mu.RUnlock()
	off, ok := e.partitionOffset[partition]
	return off, ok
}

// LostOffsets returns the count of detected missing offsets (expected 0).
func (e *Engine) LostOffsets() int64 {
	e.mu.RLock()
	defer e.mu.RUnlock()
	return e.lostOffsets
}

// GetLeaderboard returns deterministic sorted-set cohort rankings bounded by limit <= 100.
func (e *Engine) GetLeaderboard(cohort string, limit int) (LeaderboardResponse, error) {
	if limit <= 0 || limit > MaxLeaderboardLimit {
		return LeaderboardResponse{}, ErrInvalidLimit
	}

	e.mu.RLock()
	defer e.mu.RUnlock()

	cMap := e.cohorts[cohort]
	items := make([]Standing, 0, len(cMap))
	for _, st := range cMap {
		items = append(items, st)
	}

	sort.Slice(items, func(i, j int) bool {
		if items[i].PnlBP != items[j].PnlBP {
			return items[i].PnlBP > items[j].PnlBP
		}
		if items[i].UpdatedUnixNS != items[j].UpdatedUnixNS {
			return items[i].UpdatedUnixNS < items[j].UpdatedUnixNS
		}
		return items[i].LearnerToken < items[j].LearnerToken
	})

	if len(items) > limit {
		items = items[:limit]
	}

	entries := make([]LeaderboardEntry, len(items))
	for idx, item := range items {
		entries[idx] = LeaderboardEntry{
			Rank:               idx + 1,
			OpaqueLearnerToken: item.LearnerToken,
			PnlBP:              item.PnlBP,
		}
	}

	var staleAsOfCopy *string
	if e.pscDegraded && e.staleAsOf != nil {
		val := *e.staleAsOf
		staleAsOfCopy = &val
	}

	return LeaderboardResponse{
		Cohort:    cohort,
		Entries:   entries,
		Stale:     e.pscDegraded,
		StaleAsOf: staleAsOfCopy,
	}, nil
}

// DeleteLearner performs DSAR hard-delete across all cohorts and prevents replay resurrection.
func (e *Engine) DeleteLearner(token string) bool {
	trimmed := strings.TrimSpace(token)
	if trimmed == "" {
		return false
	}

	e.mu.Lock()
	defer e.mu.Unlock()

	found := false
	for cohort, cMap := range e.cohorts {
		if _, ok := cMap[trimmed]; ok {
			delete(cMap, trimmed)
			found = true
		}
		if len(cMap) == 0 {
			delete(e.cohorts, cohort)
		}
	}

	// Scrub matching learner events from the replay ledger as well.
	filtered := e.ledger[:0]
	for _, ev := range e.ledger {
		if ev.Payload.LearnerToken == trimmed {
			found = true
			continue
		}
		filtered = append(filtered, ev)
	}
	e.ledger = filtered
	e.deletedLearners[trimmed] = struct{}{}
	return found
}

func (e *Engine) resolveTimestampNSLocked(emittedUTC string) int64 {
	if emittedUTC != "" {
		if parsed, err := time.Parse(time.RFC3339Nano, emittedUTC); err == nil {
			return parsed.UTC().UnixNano()
		}
	}
	e.clockSeq++
	return e.clockSeq
}

func resolveCohort(ev OutboxEvent) string {
	if strings.TrimSpace(ev.Cohort) != "" {
		return ev.Cohort
	}
	if strings.TrimSpace(ev.Payload.Cohort) != "" {
		return ev.Payload.Cohort
	}
	if strings.TrimSpace(ev.Arena) != "" {
		return ev.Arena
	}
	return "global"
}
