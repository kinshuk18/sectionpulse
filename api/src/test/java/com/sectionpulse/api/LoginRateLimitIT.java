package com.sectionpulse.api;

import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.notNullValue;

import io.restassured.RestAssured;
import io.restassured.http.ContentType;
import io.restassured.response.Response;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;

/** Its own application context, so blocking the test client here cannot affect ApiIT. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "sectionpulse.login.max-failures=3")
@ActiveProfiles("it")
class LoginRateLimitIT {
    @LocalServerPort
    int port;

    private Response login(String password) {
        return given().contentType(ContentType.JSON).body(Map.of("username", "viewer", "password", password))
                .post("/api/auth/login");
    }

    @Test
    void repeatedFailuresAreBlocked() {
        RestAssured.port = port;
        for (int i = 0; i < 5; i++) { // successes are free
            login("it-viewer-password").then().statusCode(200);
        }
        for (int i = 0; i < 3; i++) {
            login("wrong-password").then().statusCode(401);
        }
        login("wrong-password").then().statusCode(429).header("Retry-After", notNullValue());
        // even the right password waits, and a forged forwarding header does not help
        login("it-viewer-password").then().statusCode(429);
        given().header("X-Forwarded-For", "203.0.113.9").contentType(ContentType.JSON)
                .body(Map.of("username", "viewer", "password", "it-viewer-password"))
                .post("/api/auth/login").then().statusCode(429);
    }
}
