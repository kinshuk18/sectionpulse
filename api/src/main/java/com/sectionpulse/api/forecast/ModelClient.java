package com.sectionpulse.api.forecast;

import com.sectionpulse.api.config.AppProperties;
import com.sectionpulse.api.forecast.ForecastDtos.ModelRequest;
import com.sectionpulse.api.forecast.ForecastDtos.ModelResponse;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Optional;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class ModelClient {
    private static final Logger log = LoggerFactory.getLogger(ModelClient.class);
    private final RestClient client;

    ModelClient(AppProperties props) {
        // HTTP/1.1: the default client would offer an h2c upgrade, which uvicorn does not accept
        HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofMillis(props.model().connectTimeoutMs())).build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(Duration.ofMillis(props.model().readTimeoutMs()));
        this.client = RestClient.builder().baseUrl(props.model().url()).requestFactory(factory).build();
    }

    /** Empty when the model service is down, slow or returns an error. */
    Optional<ModelResponse> predict(ModelRequest request) {
        try {
            return Optional.ofNullable(client.post().uri("/predict").body(request)
                    .retrieve().body(ModelResponse.class));
        } catch (RestClientException e) {
            log.warn("model service unavailable: {}", e.getMessage());
            return Optional.empty();
        }
    }
}
