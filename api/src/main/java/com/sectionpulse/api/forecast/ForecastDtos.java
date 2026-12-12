package com.sectionpulse.api.forecast;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.LocalDate;
import java.util.List;

public final class ForecastDtos {
    private ForecastDtos() {}

    public record Observation(@NotNull @Min(1) @Max(500) Integer stationNo,
                              @NotNull @Min(-120) @Max(1440) Integer delayMin) {}

    public record ForecastRequest(@NotNull @Pattern(regexp = "\\d{5}") String trainNo, @NotNull LocalDate runDate,
                                  @NotEmpty @Size(max = 500) List<@Valid @NotNull Observation> observed,
                                  @Min(2) @Max(500) Integer targetStationNo) {}

    /** source is "model", or "fallback" when the model service did not answer in time. */
    public record ForecastResponse(String source, double p50, Double p90, int carryForward,
                                   Double historicalMedian, int historyRuns, int targetStationNo,
                                   String targetStationCode, String disclaimer) {}

    record ModelObservation(@JsonProperty("station_no") int stationNo, @JsonProperty("delay_min") int delayMin) {}

    record ModelRequest(@JsonProperty("train_no") String trainNo, @JsonProperty("run_date") String runDate,
                        List<ModelObservation> observed,
                        @JsonProperty("target_station_no") int targetStationNo) {}

    record ModelResponse(double p50, double p90) {}
}
