#syntax=docker/dockerfile:1.7

# ---- Build stage ----
FROM golang:1.22-alpine AS builder
WORKDIR /src

# Leverage layer caching for module downloads
COPY go.mod ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download

COPY . .

# Static, stripped, reproducible binary. CGO disabled to avoid libc deps
# in the final minimal image.
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -trimpath -ldflags="-s -w" -o /out/sample-go-app .

# ---- Final stage: distroless, non-root, minimal attack surface ----
FROM gcr.io/distroless/static-debian12:nonroot AS final

WORKDIR /app
COPY --from=builder /out/sample-go-app /app/sample-go-app

# distroless:nonroot already runs as uid 65532 ("nonroot") — no root user.
USER nonroot:nonroot

EXPOSE 8080
ENV PORT=8080

# Exec-form CMD does not support shell operators like `|| exit 1` — Docker
# reads the probe binary's own exit code (0 = healthy, nonzero = unhealthy),
# which main.go's -healthcheck flag already returns correctly on its own.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD ["/app/sample-go-app", "-healthcheck"]

ENTRYPOINT ["/app/sample-go-app"]
