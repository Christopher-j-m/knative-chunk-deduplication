package registry

import (
	"context"
	"errors"
	"io"
	"math/rand/v2"
	"net/http"
	"strconv"
	"syscall"
	"time"
)

// Settings for how often and how long the client repeats a request the registry turned away
type RetryPolicy struct {
	MaxRetries     int           // How many times the client repeats a request the registry refused or throttled
	InitialBackoff time.Duration // backoff before the first repeat, which doubles for each further attempt...
	Budget         time.Duration // ...but the total time spent on all attempts is limited to this budget
	MaxRetryAfter  time.Duration // max waiting time the client accepts when the registry asks for a pause before the next attempt
}

// The default retry policy (for easier experiment setup => less params)
func DefaultRetryPolicy(maxRetries int) RetryPolicy {
	return RetryPolicy{
		MaxRetries:     maxRetries,
		InitialBackoff: 100 * time.Millisecond,
		Budget:         5 * time.Second,
		MaxRetryAfter:  2 * time.Second,
	}
}

func retryReason(response *http.Response, err error) string {
	if err != nil {
		switch {
		case errors.Is(err, syscall.ECONNREFUSED):
			return "connection refused"
		case errors.Is(err, syscall.ECONNRESET):
			return "connection reset"
		default:
			return ""
		}
	}

	switch response.StatusCode {
	case http.StatusTooManyRequests:
		return "http 429"
	case http.StatusServiceUnavailable:
		return "http 503"
	default:
		return ""
	}
}

// Reads and returns the Retry-After header from the registry's response, if it exists (else false)
func retryAfter(response *http.Response, now time.Time) (time.Duration, bool) {
	if response == nil {
		return 0, false
	}
	header := response.Header.Get("Retry-After")
	if header == "" {
		return 0, false
	}

	if seconds, err := strconv.Atoi(header); err == nil && seconds >= 0 {
		return time.Duration(seconds) * time.Second, true
	}
	if date, err := http.ParseTime(header); err == nil {
		return max(date.Sub(now), 0), true
	}
	return 0, false
}

// Decides the wait time before the next attempt, based on the policy and retry header of the registry
func (policy RetryPolicy) wait(attempt int, response *http.Response, now time.Time) time.Duration {
	if requested, ok := retryAfter(response, now); ok {
		return min(requested, policy.MaxRetryAfter)
	}

	// backoff doubles until the budget (max backoff) is reached with randomization
	// => to avoid all retries happening at the same time
	backoff := policy.Budget
	if attempt < 30 {
		backoff = min(policy.InitialBackoff<<attempt, policy.Budget)
	}
	half := backoff / 2
	if half <= 0 {
		return backoff
	}
	return half + rand.N(half)
}

// Send the registry request + retry according to the retry policy
func (registryClient *Client) send(request *http.Request) (*http.Response, error) {
	policy := registryClient.retries
	ctx := request.Context()
	startedAt := time.Now()

	for attempt := 0; ; attempt++ {
		response, err := registryClient.httpClient.Do(request.Clone(ctx))

		reason := retryReason(response, err)
		if reason == "" || attempt >= policy.MaxRetries {
			return response, err
		}

		// we only wait when the total time spent on all attempts is still within the backoff budget
		pause := policy.wait(attempt, response, time.Now())
		if time.Since(startedAt)+pause > policy.Budget {
			return response, err
		}

		// discard the response body and close it, so the connection can be reused for the next attempt
		if response != nil {
			_, _ = io.Copy(io.Discard, response.Body)
			response.Body.Close()
		}
		registryClient.observeRetry(reason)

		if err := sleepContext(ctx, pause); err != nil {
			return nil, err
		}
	}
}

// Count a retry of a registry request
func (registryClient *Client) observeRetry(reason string) {
	if registryClient.onRetry != nil {
		registryClient.onRetry(reason)
	}
}

func sleepContext(ctx context.Context, pause time.Duration) error {
	timer := time.NewTimer(pause)
	defer timer.Stop()

	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}
