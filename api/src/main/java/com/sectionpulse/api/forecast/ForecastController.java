package com.sectionpulse.api.forecast;

import com.sectionpulse.api.forecast.ForecastDtos.ForecastRequest;
import com.sectionpulse.api.forecast.ForecastDtos.ForecastResponse;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
@SecurityRequirement(name = "bearer")
public class ForecastController {
    private final ForecastService service;

    ForecastController(ForecastService service) {
        this.service = service;
    }

    @PostMapping("/api/forecast")
    ForecastResponse forecast(@Valid @RequestBody ForecastRequest request) {
        return service.forecast(request);
    }
}
