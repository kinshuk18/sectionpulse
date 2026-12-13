package com.sectionpulse.api.ranking;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.sectionpulse.api.domain.BottleneckDao;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.time.LocalDate;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class RankingServiceTest {
    private static final LocalDate FROM = LocalDate.of(2025, 2, 1);
    private static final LocalDate TO = LocalDate.of(2026, 2, 1);

    private final BottleneckDao dao = mock(BottleneckDao.class);
    private final AtomicLong nanos = new AtomicLong();
    private final RankingService service =
            new RankingService(dao, Duration.ofSeconds(60), new SimpleMeterRegistry(), nanos::get);

    private void databaseAnswers() {
        when(dao.rank(any(), any(), anyInt(), any(), anyInt(), anyBoolean(), any())).thenReturn(List.of());
    }

    private void rank(String zone, boolean flagged) {
        service.rank(FROM, TO, 30, zone, flagged, "share");
    }

    private void verifyDatabaseCalls(int n) {
        verify(dao, times(n)).rank(any(), any(), anyInt(), any(), anyInt(), anyBoolean(), any());
    }

    @Test
    void sameFilterIsReadOnceUntilTheTtlPasses() {
        databaseAnswers();
        rank(null, false);
        nanos.addAndGet(Duration.ofSeconds(59).toNanos());
        rank(null, false);
        verifyDatabaseCalls(1);
        nanos.addAndGet(Duration.ofSeconds(2).toNanos());
        rank(null, false);
        verifyDatabaseCalls(2);
    }

    @Test
    void differentFiltersAreCachedApart() {
        databaseAnswers();
        rank(null, false);
        rank("NR", false);
        rank(null, true);
        service.rank(FROM, TO, 31, null, false, "share");
        rank("NR", false);
        verifyDatabaseCalls(4);
    }

    @Test
    void eachSortOrderGoesToThePackageAndIsCachedApart() {
        databaseAnswers();
        for (String order : new String[] {"share", "total", "perTrain", "total"}) {
            service.rank(FROM, TO, 30, null, false, order);
        }
        verify(dao).rank(FROM, TO, 30, null, RankingService.MAX_ROWS, false, "share");
        verify(dao).rank(FROM, TO, 30, null, RankingService.MAX_ROWS, false, "total");
        verify(dao).rank(FROM, TO, 30, null, RankingService.MAX_ROWS, false, "perTrain");
        verifyDatabaseCalls(3);
    }

    @Test
    void refreshDropsCachedRankings() {
        databaseAnswers();
        rank(null, false);
        service.refresh();
        rank(null, false);
        var order = inOrder(dao);
        order.verify(dao).rank(any(), any(), anyInt(), any(), anyInt(), anyBoolean(), any());
        order.verify(dao).refresh();
        order.verify(dao).rank(any(), any(), anyInt(), any(), anyInt(), anyBoolean(), any());
    }

    @Test
    void aFailedReadIsNotCached() {
        when(dao.rank(any(), any(), anyInt(), any(), anyInt(), anyBoolean(), any()))
                .thenThrow(new IllegalStateException("database down")).thenReturn(List.of());
        try {
            rank(null, false);
        } catch (IllegalStateException expected) {
            // the next call must try again
        }
        assertEquals(List.of(), service.rank(FROM, TO, 30, null, false, "share"));
        verifyDatabaseCalls(2);
    }
}
