package com.sectionpulse.api.web;

import static org.assertj.core.api.Assertions.assertThat;

import com.sectionpulse.api.domain.BottleneckDao.Bottleneck;
import java.util.List;
import org.junit.jupiter.api.Test;

class SortTest {

    private static Bottleneck row(long id, String from, double perTrain, long runs, double share) {
        return new Bottleneck(id, from, "ZZZ", null, null, null, null, null, null, null, 120, runs, share, perTrain,
                null, null);
    }

    private static final Bottleneck A = row(1, "AAA", 60, 10, 0.9);   // 600 minutes in all
    private static final Bottleneck B = row(2, "BBB", 10, 600, 0.5);  // 6,000
    private static final Bottleneck C = row(3, "CCC", 30, 100, 0.7);  // 3,000
    private static final List<Bottleneck> PACKAGE_ORDER = List.of(A, C, B);

    private static List<Long> ids(List<Bottleneck> rows) {
        return rows.stream().map(Bottleneck::sectionId).toList();
    }

    @Test
    void shareKeepsThePackageOrder() {
        assertThat(ids(SectionController.sorted(PACKAGE_ORDER, "share"))).containsExactly(1L, 3L, 2L);
    }

    @Test
    void totalAndPerTrainReorder() {
        assertThat(ids(SectionController.sorted(PACKAGE_ORDER, "total"))).containsExactly(2L, 3L, 1L);
        assertThat(ids(SectionController.sorted(PACKAGE_ORDER, "perTrain"))).containsExactly(1L, 3L, 2L);
    }
}
