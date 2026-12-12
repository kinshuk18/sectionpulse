package com.sectionpulse.api.security;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LoginRateLimiterTest {
    static final class TestClock extends Clock {
        Instant now = Instant.parse("2026-01-01T00:00:00Z");

        @Override public Instant instant() { return now; }
        @Override public ZoneId getZone() { return ZoneOffset.UTC; }
        @Override public Clock withZone(ZoneId zone) { return this; }
    }

    @Test
    void blocksAfterTheLimitUntilTheWindowEnds() {
        TestClock clock = new TestClock();
        LoginRateLimiter limiter = new LoginRateLimiter(2, Duration.ofSeconds(60), clock);
        assertEquals(0, limiter.acquire("a"));
        assertEquals(0, limiter.acquire("a"));
        assertEquals(60, limiter.acquire("a"));
        assertEquals(0, limiter.acquire("b")); // other clients are unaffected
        clock.now = clock.now.plusSeconds(45);
        assertEquals(15, limiter.acquire("a"));
        clock.now = clock.now.plusSeconds(15);
        assertEquals(0, limiter.acquire("a"));
    }

    @Test
    void successfulLoginsDoNotUseUpTheAllowance() {
        LoginRateLimiter limiter = new LoginRateLimiter(1, Duration.ofSeconds(60), new TestClock());
        for (int i = 0; i < 5; i++) {
            assertEquals(0, limiter.acquire("a"));
            limiter.release("a");
        }
    }
}
