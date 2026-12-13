package com.sectionpulse.api.web;

import com.sectionpulse.api.domain.BottleneckDao;
import com.sectionpulse.api.domain.Repositories.SectionDays;
import com.sectionpulse.api.domain.Repositories.Sections;
import com.sectionpulse.api.domain.Repositories.Stations;
import com.sectionpulse.api.domain.Section;
import com.sectionpulse.api.ranking.RankingService;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
@SecurityRequirement(name = "bearer")
public class SectionController {
    public record DayPoint(LocalDate date, int observations, int observationsAdding, int sumDelayAdded,
                           int medianDelayAdded) {}

    public record Series(long sectionId, String fromCode, String toCode, List<DayPoint> days) {}

    private final RankingService rankings;
    private final Sections sections;
    private final SectionDays sectionDays;
    private final Stations stations;

    SectionController(RankingService rankings, Sections sections, SectionDays sectionDays, Stations stations) {
        this.rankings = rankings;
        this.sections = sections;
        this.sectionDays = sectionDays;
        this.stations = stations;
    }

    /** One page of the ranking. X-Total-Count is the number of rows that can be paged through. */
    @GetMapping("/bottlenecks")
    ResponseEntity<List<BottleneckDao.Bottleneck>> ranking(
            @RequestParam(defaultValue = "2025-02") YearMonth from,
            @RequestParam(defaultValue = "2026-02") YearMonth to,
            @RequestParam(defaultValue = "30") @Min(1) @Max(400) int minDays,
            @RequestParam(required = false) @Pattern(regexp = "[A-Z]{1,8}") String zone,
            @RequestParam(defaultValue = "50") @Min(1) @Max(500) int limit,
            @RequestParam(defaultValue = "false") boolean flagged,
            @RequestParam(defaultValue = "0") @Min(0) @Max(499) int page,
            @RequestParam(defaultValue = "share") @Pattern(regexp = "share|total|perTrain") String sort) {
        if (from.isAfter(to)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "from must not be after to");
        }
        List<BottleneckDao.Bottleneck> all = sorted(rankings.rank(from.atDay(1), to.atDay(1), minDays, zone, flagged), sort);
        int first = Math.min(page * limit, all.size());
        return ResponseEntity.ok().header("X-Total-Count", String.valueOf(all.size()))
                .body(all.subList(first, Math.min(first + limit, all.size())));
    }

    /**
     * share: the PL/SQL package's order (share of days with delay), unchanged. total: minutes lost over the
     * period (minutes per train times train runs). perTrain: minutes per train. Ties by station codes.
     */
    static List<BottleneckDao.Bottleneck> sorted(List<BottleneckDao.Bottleneck> rows, String sort) {
        Comparator<BottleneckDao.Bottleneck> key = switch (sort) {
            case "total" -> Comparator.comparingDouble(b -> -b.meanDelayAdded() * b.observations());
            case "perTrain" -> Comparator.comparingDouble(b -> -b.meanDelayAdded());
            default -> null;
        };
        if (key == null) return rows;
        return rows.stream()
                .sorted(key.thenComparing(BottleneckDao.Bottleneck::fromCode).thenComparing(BottleneckDao.Bottleneck::toCode))
                .toList();
    }

    @GetMapping("/zones")
    List<String> zones() {
        return stations.zones();
    }

    @GetMapping("/sections/{id}/series")
    Series series(@PathVariable long id,
                  @RequestParam(defaultValue = "2025-02-01") LocalDate from,
                  @RequestParam(defaultValue = "2026-02-28") LocalDate to) {
        Section s = sections.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown section"));
        List<DayPoint> days = sectionDays.series(id, from, to).stream()
                .map(d -> new DayPoint(d.getId().runDate(), d.getObservations(), d.getObservationsAdding(),
                        d.getSumDelayAdded(), d.getMedianDelayAdded()))
                .toList();
        return new Series(id, s.getFromCode(), s.getToCode(), days);
    }

    @PostMapping("/admin/refresh")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void refresh() {
        rankings.refresh();
    }
}
