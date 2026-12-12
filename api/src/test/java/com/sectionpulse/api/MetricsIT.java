package com.sectionpulse.api;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.containsString;

import io.restassured.RestAssured;
import io.restassured.http.ContentType;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;

/** The scrape endpoint as docker compose configures it. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.endpoints.web.exposure.include=health,prometheus")
@AutoConfigureObservability
@ActiveProfiles("it")
class MetricsIT {
    @LocalServerPort
    int port;

    @Test
    void prometheusSeesRequestsAndLogins() {
        RestAssured.port = port;
        given().contentType(ContentType.JSON)
                .body(Map.of("username", "viewer", "password", "it-viewer-password"))
                .post("/api/auth/login").then().statusCode(200);
        given().get("/actuator/prometheus").then().statusCode(200)
                .body(containsString("http_server_requests_seconds_bucket"))
                .body(containsString("sectionpulse_login_total{outcome=\"success\"}"));
    }
}
