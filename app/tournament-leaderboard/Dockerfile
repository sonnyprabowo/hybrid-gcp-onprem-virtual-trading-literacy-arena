FROM golang:1.23-alpine AS builder
WORKDIR /src
COPY go.mod go.sum ./
COPY cmd ./cmd
COPY internal ./internal
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -buildmode=pie -ldflags="-s -w" -o /out/tournament-leaderboard ./cmd/leaderboard

FROM gcr.io/distroless/static-debian12:nonroot
USER 10001:10001
COPY --from=builder /out/tournament-leaderboard /tournament-leaderboard
EXPOSE 8082
ENTRYPOINT ["/tournament-leaderboard"]
