package com.sectionpulse.api.web;

import com.sectionpulse.api.domain.Repositories.Stations;
import com.sectionpulse.api.domain.Repositories.TrainStops;
import com.sectionpulse.api.domain.Repositories.Trains;
import com.sectionpulse.api.domain.Station;
import com.sectionpulse.api.domain.Train;
import com.sectionpulse.api.domain.TrainStop;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.data.domain.Limit;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/trains")
@SecurityRequirement(name = "bearer")
public class TrainController {
    public record TrainSummary(String trainNo, String name, String typeCode, int stopCount) {}

    public record Stop(int stationNo, String code, String name, BigDecimal lat, BigDecimal lon,
                       Integer medianDelay, Integer p90Delay, Integer historyRuns) {}

    public record TrainDetail(TrainSummary train, List<Stop> stops) {}

    private final Trains trains;
    private final TrainStops trainStops;
    private final Stations stations;

    TrainController(Trains trains, TrainStops trainStops, Stations stations) {
        this.trains = trains;
        this.trainStops = trainStops;
        this.stations = stations;
    }

    @GetMapping
    List<TrainSummary> search(@RequestParam @Size(min = 2, max = 30) @Pattern(regexp = "[A-Za-z0-9 ]+") String q) {
        return trains.search(q, Limit.of(20)).stream().map(TrainController::summary).toList();
    }

    @GetMapping("/{trainNo}")
    TrainDetail detail(@PathVariable @Pattern(regexp = "\\d{5}") String trainNo) {
        Train train = trains.findById(trainNo)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown train"));
        List<TrainStop> stops = trainStops.findByTrainNoOrderByStationNo(trainNo);
        Map<String, Station> byCode = stations.findAllById(stops.stream().map(TrainStop::getStationCode).toList())
                .stream().collect(Collectors.toMap(Station::getCode, Function.identity()));
        return new TrainDetail(summary(train), stops.stream().map(s -> {
            Station st = byCode.get(s.getStationCode());
            return new Stop(s.getStationNo(), s.getStationCode(), st == null ? null : st.getName(),
                    st == null ? null : st.getLat(), st == null ? null : st.getLon(),
                    s.getMedianDelay(), s.getP90Delay(), s.getHistoryRuns());
        }).toList());
    }

    private static TrainSummary summary(Train t) {
        return new TrainSummary(t.getTrainNo(), t.getName(), t.getTypeCode(), t.getStopCount());
    }
}
