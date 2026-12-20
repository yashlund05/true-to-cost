"""Thread-safe in-memory token-bucket rate limiter for dev / single-instance use.

Default tiers match docs/SECURITY.md Section 1.7:
- general: 60 req/min
- upload:  10 req/min
- ai:       5 req/min
- sample:  10 req/min
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitRule:
    """Rate limit configuration expressed as `requests` per `window_seconds`."""

    requests: int
    window_seconds: float = 60.0

    @property
    def refill_per_second(self) -> float:
        return self.requests / self.window_seconds


@dataclass(frozen=True)
class RateLimitDecision:
    """Outcome of a single rate-limit check."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int = 0


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


DEFAULT_TIERS: dict[str, RateLimitRule] = {
    "general": RateLimitRule(requests=60, window_seconds=60.0),
    "upload": RateLimitRule(requests=10, window_seconds=60.0),
    "ai": RateLimitRule(requests=5, window_seconds=60.0),
    "sample": RateLimitRule(requests=10, window_seconds=60.0),
}


class TokenBucketRateLimiter:
    """Thread-safe in-memory token-bucket limiter with injectable clock."""

    def __init__(
        self,
        rule: RateLimitRule,
        *,
        now_fn: Callable[[], float] | None = None,
        max_buckets: int = 10_000,
    ) -> None:
        if rule.requests <= 0 or rule.window_seconds <= 0:
            raise ValueError(
                "RateLimitRule requests and window_seconds must be positive."
            )
        self.rule = rule
        self._now_fn = now_fn or time.monotonic
        self._max_buckets = max_buckets
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.Lock()

    def _evict_stale(self, now: float) -> None:
        if len(self._buckets) < self._max_buckets:
            return
        ttl = self.rule.window_seconds * 2.0
        stale_keys = [
            k for k, b in self._buckets.items() if (now - b.last_refill) >= ttl
        ]
        for k in stale_keys:
            self._buckets.pop(k, None)
        if len(self._buckets) >= self._max_buckets:
            oldest_key = min(self._buckets, key=lambda k: self._buckets[k].last_refill)
            self._buckets.pop(oldest_key, None)

    def check(self, key: str, cost: float = 1.0) -> RateLimitDecision:
        """Consume `cost` tokens for `key` if available and return decision."""
        if cost <= 0:
            raise ValueError("cost must be positive.")

        with self._lock:
            now = self._now_fn()
            bucket = self._buckets.get(key)
            if bucket is None:
                self._evict_stale(now)
                bucket = _Bucket(tokens=float(self.rule.requests), last_refill=now)
                self._buckets[key] = bucket
            else:
                elapsed = max(0.0, now - bucket.last_refill)
                if elapsed > 0:
                    bucket.tokens = min(
                        float(self.rule.requests),
                        bucket.tokens + elapsed * self.rule.refill_per_second,
                    )
                    bucket.last_refill = now

            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return RateLimitDecision(
                    allowed=True,
                    limit=self.rule.requests,
                    remaining=math.floor(bucket.tokens),
                    retry_after_seconds=0,
                )

            deficit = cost - bucket.tokens
            retry_after = max(1, math.ceil(deficit / self.rule.refill_per_second))
            return RateLimitDecision(
                allowed=False,
                limit=self.rule.requests,
                remaining=0,
                retry_after_seconds=retry_after,
            )

    def reset(self, key: str | None = None) -> None:
        """Clear one key or all buckets (useful in tests)."""
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)


class MultiTierRateLimiter:
    """Convenience wrapper providing named rate-limit tiers."""

    def __init__(
        self,
        tiers: dict[str, RateLimitRule] | None = None,
        *,
        now_fn: Callable[[], float] | None = None,
    ) -> None:
        selected = tiers or DEFAULT_TIERS
        self._limiters: dict[str, TokenBucketRateLimiter] = {
            name: TokenBucketRateLimiter(rule, now_fn=now_fn)
            for name, rule in selected.items()
        }

    def check(self, tier: str, key: str, cost: float = 1.0) -> RateLimitDecision:
        if tier not in self._limiters:
            raise KeyError(f"Unknown rate limit tier: {tier}")
        return self._limiters[tier].check(key, cost=cost)

    def reset(self, tier: str | None = None) -> None:
        if tier is None:
            for limiter in self._limiters.values():
                limiter.reset()
        elif tier in self._limiters:
            self._limiters[tier].reset()
