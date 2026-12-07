package server

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/example/virtual-trading-arena/tournament-leaderboard/internal/ranking"
)

const (
	// MaxBodyBytes caps inbound JSON payloads at 64 KB.
	MaxBodyBytes = 65536
	// RequestTimeout bounds server read/write and query deadlines.
	RequestTimeout = 2 * time.Second
)

// ErrorResponse matches the OpenAPI ErrorResponse schema.
type ErrorResponse struct {
	Code    string `json:"code"`
	Message string `json:"message"`
}

// HealthStatus matches the OpenAPI HealthStatus schema.
type HealthStatus struct {
	Status  string `json:"status"`
	Service string `json:"service"`
}

// DsarDeleteReceipt matches the OpenAPI DsarDeleteReceipt schema.
type DsarDeleteReceipt struct {
	SubjectToken string `json:"subject_token"`
	Deleted      bool   `json:"deleted"`
	DeletedUTC   string `json:"deleted_utc"`
}

// NewHandler wires the HTTP routes onto a standard ServeMux.
func NewHandler(engine *ranking.Engine) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/v1/healthz", handleHealthz)
	mux.HandleFunc("GET /api/v1/readyz", handleReadyz(engine))
	mux.HandleFunc("GET /api/v1/leaderboards/{cohort}", handleGetLeaderboard(engine))
	mux.HandleFunc("POST /api/v1/internal/outbox", handlePostOutbox(engine))
	mux.HandleFunc("DELETE /api/v1/me", handleDeleteMe(engine))
	return mux
}

// NewHTTPServer creates an HTTP server with 2 s read/write timeouts.
func NewHTTPServer(addr string, engine *ranking.Engine) *http.Server {
	return &http.Server{
		Addr:              addr,
		Handler:           NewHandler(engine),
		ReadTimeout:       RequestTimeout,
		ReadHeaderTimeout: RequestTimeout,
		WriteTimeout:      RequestTimeout,
		IdleTimeout:       30 * time.Second,
	}
}

func handleHealthz(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, HealthStatus{
		Status:  "ok",
		Service: "tournament-leaderboard",
	})
}

func handleReadyz(engine *ranking.Engine) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		region := r.URL.Query().Get("region")
		status, ok := engine.RegionalReadiness(region)
		if !ok {
			writeJSON(w, http.StatusServiceUnavailable, ErrorResponse{
				Code:    "REGION_UNREADY",
				Message: "local region is draining or unready",
			})
			return
		}
		writeJSON(w, http.StatusOK, status)
	}
}

func handleGetLeaderboard(engine *ranking.Engine) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), RequestTimeout)
		defer cancel()

		if err := ctx.Err(); err != nil {
			writeJSON(w, http.StatusGatewayTimeout, ErrorResponse{
				Code:    "DEADLINE_EXCEEDED",
				Message: "leaderboard query deadline exceeded",
			})
			return
		}

		cohort := strings.TrimSpace(r.PathValue("cohort"))
		if cohort == "" || len(cohort) > 64 {
			writeJSON(w, http.StatusBadRequest, ErrorResponse{
				Code:    "INVALID_COHORT",
				Message: "cohort must be 1..64 characters",
			})
			return
		}

		limit := ranking.DefaultLeaderboardLimit
		if raw := strings.TrimSpace(r.URL.Query().Get("limit")); raw != "" {
			parsed, err := strconv.Atoi(raw)
			if err != nil {
				writeJSON(w, http.StatusBadRequest, ErrorResponse{
					Code:    "INVALID_LIMIT",
					Message: "limit must be an integer between 1 and 100",
				})
				return
			}
			limit = parsed
		}

		resp, err := engine.GetLeaderboard(cohort, limit)
		if err != nil {
			if errors.Is(err, ranking.ErrInvalidLimit) {
				writeJSON(w, http.StatusBadRequest, ErrorResponse{
					Code:    "INVALID_LIMIT",
					Message: "limit must be between 1 and 100",
				})
				return
			}
			writeJSON(w, http.StatusInternalServerError, ErrorResponse{
				Code:    "INTERNAL_ERROR",
				Message: err.Error(),
			})
			return
		}

		writeJSON(w, http.StatusOK, resp)
	}
}

func handlePostOutbox(engine *ranking.Engine) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, MaxBodyBytes)
		body, err := io.ReadAll(r.Body)
		if err != nil {
			var maxBytesErr *http.MaxBytesError
			if errors.As(err, &maxBytesErr) {
				writeJSON(w, http.StatusRequestEntityTooLarge, ErrorResponse{
					Code:    "PAYLOAD_TOO_LARGE",
					Message: "request body exceeds 65536 byte ceiling",
				})
				return
			}
			writeJSON(w, http.StatusBadRequest, ErrorResponse{
				Code:    "READ_ERROR",
				Message: "unable to read request body",
			})
			return
		}

		var ev ranking.OutboxEvent
		if err := json.Unmarshal(body, &ev); err != nil {
			writeJSON(w, http.StatusBadRequest, ErrorResponse{
				Code:    "INVALID_JSON",
				Message: "invalid outbox event payload",
			})
			return
		}

		res, err := engine.ApplyOutboxEvent(ev)
		if err != nil {
			if errors.Is(err, ranking.ErrOffsetGap) {
				writeJSON(w, http.StatusConflict, ErrorResponse{
					Code:    "OFFSET_GAP",
					Message: err.Error(),
				})
				return
			}
			writeJSON(w, http.StatusBadRequest, ErrorResponse{
				Code:    "INVALID_EVENT",
				Message: err.Error(),
			})
			return
		}

		writeJSON(w, http.StatusOK, res)
	}
}

func handleDeleteMe(engine *ranking.Engine) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		token := extractLearnerToken(r)
		if token == "" {
			writeJSON(w, http.StatusUnauthorized, ErrorResponse{
				Code:    "UNAUTHORIZED",
				Message: "missing learner token",
			})
			return
		}

		if !engine.DeleteLearner(token) {
			writeJSON(w, http.StatusNotFound, ErrorResponse{
				Code:    "NOT_FOUND",
				Message: "learner already absent",
			})
			return
		}

		writeJSON(w, http.StatusOK, DsarDeleteReceipt{
			SubjectToken: token,
			Deleted:      true,
			DeletedUTC:   time.Now().UTC().Format(time.RFC3339),
		})
	}
}

func extractLearnerToken(r *http.Request) string {
	if tok := strings.TrimSpace(r.Header.Get("X-Learner-Token")); tok != "" {
		return tok
	}
	auth := strings.TrimSpace(r.Header.Get("Authorization"))
	if strings.HasPrefix(strings.ToLower(auth), "bearer ") {
		return strings.TrimSpace(auth[7:])
	}
	return ""
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(payload)
}
