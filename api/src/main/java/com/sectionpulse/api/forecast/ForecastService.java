package com.sectionpulse.api.forecast;

import com.sectionpulse.api.domain.Repositories.TrainStops;
import com.sectionpulse.api.domain.TrainStop;
import com.sectionpulse.api.forecast.ForecastDtos.ForecastRequest;
import com.sectionpulse.api.forecast.ForecastDtos.ForecastResponse;
import com.sectionpulse.api.forecast.ForecastDtos.ModelObservation;
import com.sectionpulse.api.forecast.ForecastDtos.ModelRequest;
import com.sectionpulse.api.forecast.ForecastDtos.Observation;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Comparator;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ForecastService {
    static final String DISCLAIMER = "Scraped third-party public data, not official CRIS/NTES/RTIS data.";

    private final TrainStops trainStops;
    private final ModelClient model;

    private final MeterRegistry meters;

    ForecastService(TrainStops trainStops, ModelClient model, MeterRegistry meters) {
        this.meters = meters;
        this.trainStops = trainStops;
        this.model = model;
    }

    ForecastResponse forecast(ForecastRequest req) {
        List<TrainStop> route = trainStops.findByTrainNoOrderByStationNo(req.trainNo());
        if (route.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown train");
        }
        Observation current = req.observed().stream()
                .max(Comparator.comparing(Observation::stationNo)).orElseThrow();
        int last = route.get(route.size() - 1).getStationNo();
        int target = req.targetStationNo() == null ? last : req.targetStationNo();
        if (target <= current.stationNo() || target > last) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,
                    "target must be after stop " + current.stationNo() + " and at most " + last);
        }
        TrainStop stop = route.stream().filter(s -> s.getStationNo() == target).findFirst().orElse(null);
        Integer median = stop == null ? null : stop.getMedianDelay();
        Integer p90 = stop == null ? null : stop.getP90Delay();
        int runs = stop == null || stop.getHistoryRuns() == null ? 0 : stop.getHistoryRuns();
        String code = stop == null ? null : stop.getStationCode();
        int carry = current.delayMin();

        ForecastResponse response = model.predict(new ModelRequest(req.trainNo(), req.runDate().toString(),
                        req.observed().stream()
                                .map(o -> new ModelObservation(o.stationNo(), o.delayMin())).toList(),
                        target))
                .map(m -> new ForecastResponse("model", m.p50(), m.p90(), carry, asDouble(median), runs, target,
                        code, DISCLAIMER))
                // no model: current delay carries forward, upper value from history if there is any
                .orElseGet(() -> new ForecastResponse("fallback", carry,
                        p90 == null ? null : (double) Math.max(carry, p90), carry, asDouble(median), runs, target,
                        code, DISCLAIMER));
        meters.counter("sectionpulse.forecast", "source", response.source()).increment();
        return response;
    }

    private static Double asDouble(Integer value) {
        return value == null ? null : value.doubleValue();
    }
}
