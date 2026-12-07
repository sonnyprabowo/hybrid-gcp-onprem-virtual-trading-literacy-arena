# Multi-stage deterministic Rust build for paper-matching-engine
FROM rust:1.83-slim-bookworm AS builder

WORKDIR /build
COPY Cargo.toml Cargo.lock ./
COPY src ./src

RUN cargo build --release --locked

FROM debian:bookworm-slim AS runtime

RUN groupadd --gid 10001 arena && \
    useradd --uid 10001 --gid 10001 --home-dir /nonexistent --shell /usr/sbin/nologin arena

COPY --from=builder /build/target/release/paper-matching-engine /usr/local/bin/paper-matching-engine

ENV BIND_ADDR=0.0.0.0:8080 \
    ARENA_REGION=us-central1

EXPOSE 8080
USER 10001

ENTRYPOINT ["/usr/local/bin/paper-matching-engine"]
