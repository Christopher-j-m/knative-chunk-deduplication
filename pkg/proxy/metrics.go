package proxy

import (
	"context"
	"errors"
	"regexp"
	"strings"

	"github.com/prometheus/client_golang/prometheus"
)

// Metrics for the chunk proxy
type Metrics struct {
	DigestMismatches    prometheus.Counter
	LookupSeconds       *prometheus.HistogramVec
	RegistryFetchErrors *prometheus.CounterVec
	RegistryRetries     *prometheus.CounterVec
}

func NewMetrics(registerer prometheus.Registerer) *Metrics {
	allMetrics := &Metrics{
		DigestMismatches: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "cache_digest_mismatch_total",
			Help: "Amount of time the cluster cache returned a chunk with a digest that did not match the one in the nydus bootstrap",
		}),
		LookupSeconds: prometheus.NewHistogramVec(prometheus.HistogramOpts{
			Name:    "proxy_cache_lookup_seconds",
			Help:    "Time spent waiting for the cluster cache to answer a chunk request",
			Buckets: prometheus.ExponentialBuckets(0.0001, 2, 14),
		}, []string{"outcome"}),
		RegistryFetchErrors: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "registry_fetch_errors_total",
			Help: "Failed registry requests",
		}, []string{"reason"}),
		RegistryRetries: prometheus.NewCounterVec(prometheus.CounterOpts{
			Name: "registry_fetch_retries_total",
			Help: "Registry requests that were retried after a refusal or throttling answer",
		}, []string{"reason"}),
	}

	// Count the connection refused and throttled registry requests as well as the other errors that are not retried
	for _, reason := range []string{"http 429", "connection refused", "other"} {
		allMetrics.RegistryFetchErrors.WithLabelValues(reason)
	}
	for _, reason := range []string{"http 429", "http 503", "connection refused", "connection reset"} {
		allMetrics.RegistryRetries.WithLabelValues(reason)
	}

	if registerer != nil {
		registerer.MustRegister(
			allMetrics.DigestMismatches,
			allMetrics.LookupSeconds,
			allMetrics.RegistryFetchErrors,
			allMetrics.RegistryRetries,
		)
	}
	return allMetrics
}

var unexpectedStatus = regexp.MustCompile(`unexpected status (\d{3})`)

// Returns a string that describes the reason for a failed registry fetch
func registryFailureReason(err error) string {
	message := err.Error()
	if strings.Contains(message, "connection refused") {
		return "connection refused"
	}
	if status := unexpectedStatus.FindStringSubmatch(message); status != nil {
		return "http " + status[1]
	}
	return "other"
}

// Count a failed registry request
func (allMetrics *Metrics) recordRegistryFailure(err error) {
	if errors.Is(err, context.Canceled) {
		return
	}
	allMetrics.RegistryFetchErrors.WithLabelValues(registryFailureReason(err)).Inc()
}

// Count a retried registry request
func (allMetrics *Metrics) RecordRegistryRetry(reason string) {
	allMetrics.RegistryRetries.WithLabelValues(reason).Inc()
}
