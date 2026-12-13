package com.sectionpulse.api.insights;

import com.fasterxml.jackson.databind.JsonNode;
import com.sectionpulse.api.domain.Repositories.SectionDays;
import com.sectionpulse.api.domain.Repositories.Sections;
import com.sectionpulse.api.domain.Repositories.Stations;
import com.sectionpulse.api.domain.Section;
import com.sectionpulse.api.domain.Station;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.constraints.Pattern;
import java.time.LocalDate;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/** Plain summaries over credible sections only. They describe patterns, never causes. */
@RestController
@RequestMapping("/api/insights")
@SecurityRequirement(name = "bearer")
public class InsightsController {
    public record Day(LocalDate date, int trainRuns, double minutesPerTrainRun) {}

    public record SectionCard(String fromCode, String toCode, String fromName, String toName, int days,
                              long trainRuns, int trains, double minutesPerTrainRun, double shareOfDays,
                              String sentence, List<Day> daily) {}

    private final InsightsService insights;
    private final Sections sections;
    private final SectionDays sectionDays;
    private final Stations stations;

    InsightsController(InsightsService insights, Sections sections, SectionDays sectionDays, Stations stations) {
        this.insights = insights;
        this.sections = sections;
        this.sectionDays = sectionDays;
        this.stations = stations;
    }

    @GetMapping("/concentration")
    JsonNode concentration() {
        return insights.view("concentration");
    }

    @GetMapping("/zones")
    JsonNode zones() {
        return insights.view("zones");
    }

    @GetMapping("/months")
    JsonNode months() {
        return insights.view("months");
    }

    /** 404 when there is no card: flagged as suspect, or too small a sample. */
    @GetMapping("/cards/{from}/{to}")
    SectionCard card(@PathVariable @Pattern(regexp = "[A-Z0-9]{1,8}") String from,
                     @PathVariable @Pattern(regexp = "[A-Z0-9]{1,8}") String to) {
        InsightsService.Card c = insights.card(from, to).orElseThrow(InsightsController::noCard);
        Section section = sections.findByFromCodeAndToCode(from, to).orElseThrow(InsightsController::noCard);
        String fromName = name(from);
        String toName = name(to);
        // hops into a train's last stop are left out, as in the figures above
        List<Day> daily = sectionDays.series(section.getId(), LocalDate.of(2025, 1, 1), LocalDate.of(2026, 12, 31))
                .stream()
                .filter(d -> d.getObservations() > d.getIntoLastStop())
                .map(d -> {
                    int runs = d.getObservations() - d.getIntoLastStop();
                    return new Day(d.getId().runDate(), runs,
                            (double) (d.getSumDelayAdded() - d.getSumAddedIntoLastStop()) / runs);
                })
                .toList();
        return new SectionCard(from, to, fromName, toName, c.days(), c.trainRuns(), c.trains(),
                c.minutesPerTrainRun(), c.shareOfDays(), InsightsService.sentence(c, fromName, toName), daily);
    }

    private String name(String code) {
        return stations.findById(code).map(Station::getName).orElse(code);
    }

    private static ResponseStatusException noCard() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND, "no summary for this section");
    }
}
