package com.sectionpulse.api.security;

import com.sectionpulse.api.config.AppProperties;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

/**
 * Fixed-window limit on failed logins per client address. Every attempt takes a slot before the
 * password is checked, so parallel guesses cannot slip through; a successful login gives it back.
 * Held in memory: it resets on restart and is not shared between instances.
 */
@Component
public class LoginRateLimiter {
    private static final int SWEEP_ABOVE = 10_000;

    private record Window(long start, int used) {}

    private final ConcurrentHashMap<String, Window> windows = new ConcurrentHashMap<>();
    private final int max;
    private final long length;
    private final Clock clock;

    @Autowired
    LoginRateLimiter(AppProperties props) {
        this(props.login().maxFailures(), Duration.ofSeconds(props.login().windowSeconds()), Clock.systemUTC());
    }

    LoginRateLimiter(int max, Duration window, Clock clock) {
        this.max = max;
        this.length = window.toMillis();
        this.clock = clock;
    }

    /** Takes a slot. Returns 0 if allowed, otherwise the seconds until the window ends. */
    long acquire(String client) {
        long now = clock.millis();
        if (windows.size() > SWEEP_ABOVE) {
            windows.values().removeIf(w -> now - w.start() >= length);
        }
        Window w = windows.compute(client, (k, old) -> old == null || now - old.start() >= length
                ? new Window(now, 1)
                : new Window(old.start(), Math.min(old.used() + 1, max + 1)));
        return w.used() <= max ? 0 : Math.max(1, (w.start() + length - now + 999) / 1000);
    }

    /** Returns the slot taken by an attempt that succeeded. */
    void release(String client) {
        windows.computeIfPresent(client, (k, w) -> new Window(w.start(), Math.max(0, w.used() - 1)));
    }
}
