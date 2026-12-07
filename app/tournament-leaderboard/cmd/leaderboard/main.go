package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/example/virtual-trading-arena/tournament-leaderboard/internal/ranking"
	"github.com/example/virtual-trading-arena/tournament-leaderboard/internal/server"
)

func main() {
	addr := envOrDefault("LEADERBOARD_ADDR", ":8082")
	region := envOrDefault("APP_REGION", "us-central1")
	mode := envOrDefault("LEADERBOARD_MODE", "production")

	for _, key := range []string{"ATLAS_PSC_ENDPOINT", "CONFLUENT_PSC_ENDPOINT"} {
		if endpoint := os.Getenv(key); endpoint != "" {
			if err := ranking.ValidatePSCEndpoint(endpoint, mode); err != nil {
				log.Fatalf("startup failed %s validation: %v", key, err)
			}
		}
	}

	engine := ranking.NewEngine(region)
	srv := server.NewHTTPServer(addr, engine)

	errCh := make(chan error, 1)
	go func() {
		log.Printf("tournament-leaderboard listening on %s (region=%s mode=%s)", addr, region, mode)
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			errCh <- err
		}
		close(errCh)
	}()

	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, syscall.SIGINT, syscall.SIGTERM)

	select {
	case err := <-errCh:
		if err != nil {
			log.Fatalf("server error: %v", err)
		}
	case <-sigCh:
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = srv.Shutdown(ctx)
	}
}

func envOrDefault(key, fallback string) string {
	if val := os.Getenv(key); val != "" {
		return val
	}
	return fallback
}
