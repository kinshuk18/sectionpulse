package com.sectionpulse.api.forecast;

import com.sectionpulse.api.config.AppProperties;
import com.sectionpulse.api.forecast.ForecastDtos.ModelRequest;
import java.util.List;

/** Test access to the package-private client. */
public final class ModelClientProbe {
    public static boolean answers(AppProperties props) {
        return new ModelClient(props, new io.micrometer.core.instrument.simple.SimpleMeterRegistry()).predict(new ModelRequest("00961", "2026-01-01", List.of(), 2)).isPresent();
    }
}
