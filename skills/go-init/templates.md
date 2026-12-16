# Go Service Templates

## main.go (new projects only)

Place at repo root for a single binary, or `cmd/<binary>/main.go` for multiple binaries.

```go
package main

import (
	"context"
	"fmt"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/prometheus/client_golang/prometheus/promhttp"
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
	"golang.org/x/term"
)

var (
	Version        = "v0.0.0"
	CommitHash     = "0000000"
	BuildTimestamp = "1970-01-01T00:00:00"
	Builder        = "unknown"
	ProjectURL     = "unknown"
)

func getEnv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func newLogger() (*zap.Logger, error) {
	level, err := zapcore.ParseLevel(getEnv("LOG_LEVEL", "info"))
	if err != nil {
		level = zapcore.InfoLevel
	}

	var cfg zap.Config
	format := getEnv("LOG_FORMAT", "auto")
	useConsole := format == "console" || (format == "auto" && term.IsTerminal(int(os.Stdout.Fd())))
	if useConsole {
		cfg = zap.NewDevelopmentConfig()
		cfg.EncoderConfig.EncodeLevel = zapcore.CapitalColorLevelEncoder
	} else {
		cfg = zap.NewProductionConfig()
	}
	cfg.Level = zap.NewAtomicLevelAt(level)
	cfg.EncoderConfig.TimeKey = "timestamp"
	cfg.EncoderConfig.EncodeTime = zapcore.ISO8601TimeEncoder
	return cfg.Build()
}

func main() {
	logger, err := newLogger()
	if err != nil {
		fmt.Fprintf(os.Stderr, "failed to init logger: %v\n", err)
		os.Exit(1)
	}
	defer logger.Sync()

	logger.Info("startup",
		zap.String("version", Version),
		zap.String("commit_hash", CommitHash),
		zap.String("build_timestamp", BuildTimestamp),
		zap.String("builder", Builder),
		zap.String("project_url", ProjectURL),
	)

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		if _, err := w.Write([]byte(`{"status":"ok"}`)); err != nil {
			logger.Warn("healthz_write_failed", zap.Error(err))
		}
	})

	// Separate listener so /metrics stays off the public app mux and stays scrapeable under load.
	metricsMux := http.NewServeMux()
	metricsMux.Handle("GET /metrics", promhttp.Handler())

	host := getEnv("HOST", "0.0.0.0")
	appSrv := &http.Server{
		Addr:         fmt.Sprintf("%s:%s", host, getEnv("PORT", "8080")),
		Handler:      mux,
		ReadTimeout:  5 * time.Second,
		WriteTimeout: 10 * time.Second,
		IdleTimeout:  120 * time.Second,
	}
	metricsSrv := &http.Server{
		Addr:         fmt.Sprintf("%s:%s", host, getEnv("METRICS_PORT", "9090")),
		Handler:      metricsMux,
		ReadTimeout:  5 * time.Second,
		WriteTimeout: 10 * time.Second,
		IdleTimeout:  120 * time.Second,
	}

	serve := func(srv *http.Server) {
		logger.Info("listening", zap.String("addr", srv.Addr))
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			logger.Fatal("server_failed", zap.String("addr", srv.Addr), zap.Error(err))
		}
	}
	go serve(appSrv)
	go serve(metricsSrv)

	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	logger.Info("shutting_down")
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	for _, srv := range []*http.Server{appSrv, metricsSrv} {
		if err := srv.Shutdown(ctx); err != nil {
			// Force-close on drain timeout to avoid SIGKILL mid-write.
			logger.Error("shutdown_failed", zap.String("addr", srv.Addr), zap.Error(err))
			if cerr := srv.Close(); cerr != nil {
				logger.Error("force_close_failed", zap.String("addr", srv.Addr), zap.Error(cerr))
			}
		}
	}
}
```

## main_test.go (new projects only)

```go
package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestHealthEndpoint(t *testing.T) {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	})

	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Errorf("expected 200, got %d", rec.Code)
	}
	if body := rec.Body.String(); body != `{"status":"ok"}` {
		t.Errorf("unexpected body: %s", body)
	}
}
```

## Makefile

```makefile
APP_NAME    := project-name
MODULE      := module-path
PKG         := .
VERSION     ?= v0.0.0
COMMIT_HASH := $(shell git rev-parse --short HEAD 2>/dev/null || echo "0000000")
BUILD_TS    := $(shell date -Iseconds)
BUILDER     := $(shell go version 2>/dev/null || echo "unknown")
PROJECT_URL ?= $(MODULE)
# Always inject against main., never the import path (see rules/golang.md).
LDFLAGS     := -s -w \
  -X 'main.Version=$(VERSION)' \
  -X 'main.CommitHash=$(COMMIT_HASH)' \
  -X 'main.BuildTimestamp=$(BUILD_TS)' \
  -X 'main.Builder=$(BUILDER)' \
  -X 'main.ProjectURL=$(PROJECT_URL)'

.PHONY: build run test lint clean docker-build docker-run

build:
	CGO_ENABLED=0 go build -ldflags="$(LDFLAGS)" -o bin/$(APP_NAME) $(PKG)

run: build
	./bin/$(APP_NAME)

test:
	go test -v -race ./...

lint:
	golangci-lint run

clean:
	rm -rf bin/

docker-build:
	docker build \
	  --build-arg VERSION="$(VERSION)" \
	  --build-arg COMMIT_HASH="$(COMMIT_HASH)" \
	  --build-arg BUILD_TIMESTAMP="$(BUILD_TS)" \
	  --build-arg PROJECT_URL="$(PROJECT_URL)" \
	  --build-arg PKG="$(PKG)" \
	  -t $(APP_NAME):local .

docker-run:
	# Bind metrics to loopback only.
	docker run --rm -p 8080:8080 -p 127.0.0.1:9090:9090 $(APP_NAME):local
```

## .golangci.yml & .gitignore

`.golangci.yml`:
```yaml
linters:
  enable:
    - bodyclose
    - gocritic
    - gosec
    - misspell
    - noctx
    - revive
    - unconvert

linters-settings:
  revive:
    rules:
      - name: exported
```

`.gitignore`:
```
bin/
*.exe
*.test
*.out
coverage.txt
.env
```
