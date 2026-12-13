package com.sectionpulse.api.ranking;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import com.sectionpulse.api.config.AppProperties;
import com.sectionpulse.api.domain.BottleneckDao;
import com.sectionpulse.api.domain.BottleneckDao.Bottleneck;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;
import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

/**
 * The ranking, cached per filter for a short time. The database aggregates every section on each
 * call, and the result changes only when the data is reloaded or refreshed. Concurrent requests
 * for a missing entry wait for one database call instead of each making their own.
 */
@Service
public class RankingService {
    /** The longest list one filter can return; pages are cut from it. The package allows no more. */
    public static final int MAX_ROWS = 500;
    private static final int MAX_FILTERS = 200;

    private record Key(LocalDate from, LocalDate to, int minDays, String zone, boolean flagged, String order) {}

    private final BottleneckDao dao;
    private final MeterRegistry meters;
    private final Cache<Key, List<Bottleneck>> cache;

    @Autowired
    RankingService(BottleneckDao dao, AppProperties props, MeterRegistry meters) {
        this(dao, Duration.ofSeconds(props.ranking().cacheTtlSeconds()), meters, Ticker.systemTicker());
    }

    RankingService(BottleneckDao dao, Duration ttl, MeterRegistry meters, Ticker ticker) {
        this.dao = dao;
        this.meters = meters;
        this.cache = Caffeine.newBuilder().expireAfterWrite(ttl).maximumSize(MAX_FILTERS).ticker(ticker)
                .recordStats().build();
        CaffeineCacheMetrics.monitor(meters, cache, "ranking");
    }

    /** order: share, total or perTrain; the package sorts, so each order has its own true top 500. */
    public List<Bottleneck> rank(LocalDate from, LocalDate to, int minDays, String zone, boolean flagged, String order) {
        return cache.get(new Key(from, to, minDays, zone, flagged, order), k ->
                // the whole database side of a ranking: waiting for a connection, PL/SQL, reading rows
                meters.timer("sectionpulse.ranking.db").record(() -> List.copyOf(
                        dao.rank(k.from(), k.to(), k.minDays(), k.zone(), MAX_ROWS, k.flagged(), k.order()))));
    }

    public void refresh() {
        dao.refresh();
        cache.invalidateAll();
    }
}
