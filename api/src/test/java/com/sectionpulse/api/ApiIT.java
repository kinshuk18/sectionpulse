package com.sectionpulse.api;

import static io.restassured.RestAssured.given;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasSize;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.notNullValue;
import static org.hamcrest.Matchers.nullValue;

import com.sun.net.httpserver.HttpServer;
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import io.restassured.RestAssured;
import io.restassured.http.ContentType;
import io.restassured.specification.RequestSpecification;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.text.ParseException;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.Map;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("it")
class ApiIT {
    /** Stands in for the model service. A run date in 2030 makes it fail. */
    static final HttpServer model = stubModel();

    @LocalServerPort
    int port;

    static HttpServer stubModel() {
        try {
            HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            server.createContext("/predict", exchange -> {
                String request = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
                byte[] body = "{\"p50\":12.5,\"p90\":33.0,\"extra\":1}".getBytes(StandardCharsets.UTF_8);
                int status = request.contains("2030-") ? 500 : 200;
                exchange.getResponseHeaders().add("Content-Type", "application/json");
                exchange.sendResponseHeaders(status, body.length);
                exchange.getResponseBody().write(body);
                exchange.close();
            });
            server.start();
            return server;
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @DynamicPropertySource
    static void modelUrl(DynamicPropertyRegistry registry) {
        registry.add("sectionpulse.model.url", () -> "http://127.0.0.1:" + model.getAddress().getPort());
    }

    @AfterAll
    static void stop() {
        model.stop(0);
    }

    @BeforeEach
    void setUp() {
        RestAssured.port = port;
    }

    private RequestSpecification as(String user) {
        String token = given().contentType(ContentType.JSON)
                .body(Map.of("username", user, "password", "it-" + user + "-password"))
                .post("/api/auth/login").then().statusCode(200).body("token", notNullValue())
                .extract().path("token");
        return given().auth().oauth2(token);
    }

    @Test
    void wrongPasswordIsRejected() {
        given().contentType(ContentType.JSON).body(Map.of("username", "viewer", "password", "nope-nope-nope"))
                .post("/api/auth/login").then().statusCode(401);
        given().contentType(ContentType.JSON).body(Map.of("username", "nobody", "password", "nope-nope-nope"))
                .post("/api/auth/login").then().statusCode(401);
    }

    /** A correctly signed token with the given expiry, using the test-only secret. */
    private static String signed(Instant expires) throws JOSEException {
        SignedJWT jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.HS256), new JWTClaimsSet.Builder()
                .issuer("sectionpulse").subject("viewer").claim("role", "VIEWER")
                .issueTime(Date.from(expires.minusSeconds(900))).expirationTime(Date.from(expires)).build());
        jwt.sign(new MACSigner("integration-test-secret-0123456789abcdef".getBytes(StandardCharsets.UTF_8)));
        return jwt.serialize();
    }

    @Test
    void tokensAreShortLivedAndExpire() throws JOSEException, ParseException {
        String token = given().contentType(ContentType.JSON)
                .body(Map.of("username", "viewer", "password", "it-viewer-password"))
                .post("/api/auth/login").then().statusCode(200).extract().path("token");
        JWTClaimsSet claims = SignedJWT.parse(token).getJWTClaimsSet();
        assertEquals(Duration.ofMinutes(15), Duration.between(
                claims.getIssueTime().toInstant(), claims.getExpirationTime().toInstant()));
        given().auth().oauth2(signed(Instant.now().plusSeconds(300))).get("/api/zones").then().statusCode(200);
        // past the 60 s clock skew that the decoder allows
        given().auth().oauth2(signed(Instant.now().minusSeconds(120))).get("/api/zones").then().statusCode(401);
    }

    @Test
    void apiNeedsAValidToken() {
        given().get("/api/bottlenecks").then().statusCode(401);
        given().auth().oauth2("not.a.token").get("/api/bottlenecks").then().statusCode(401);
    }

    @Test
    void rankingComesFromThePlsqlPackage() {
        as("viewer").get("/api/bottlenecks").then().statusCode(200)
                .body("fromCode", contains("AAA", "BBB"))
                .body("persistence", contains(1.0f, 0.5f))
                .body("meanDelayAdded", contains(5.0f, 1.0f))
                .body("[0].days", is(40))
                .body("[0].fromName", is("ALPHA"))
                .body("[1].cluster", nullValue());
    }

    @Test
    void sortOrderIsPassedToThePackageAndValidated() {
        // in the fixture section AAA-BBB leads on share, total minutes and minutes per train alike
        for (String sort : new String[] {"share", "total", "perTrain"}) {
            as("viewer").queryParam("sort", sort).get("/api/bottlenecks").then().statusCode(200)
                    .header("X-Total-Count", "2").body("fromCode", contains("AAA", "BBB"));
        }
        as("viewer").queryParam("sort", "bogus").get("/api/bottlenecks").then().statusCode(400);
    }

    @Test
    void likelyArtefactsAreRankedSeparately() {
        as("viewer").queryParam("flagged", true).get("/api/bottlenecks").then().statusCode(200)
                .body("fromCode", contains("CCC")).body("[0].artefact", is("clock"));
    }

    @Test
    void rankingFiltersAndValidates() {
        as("viewer").queryParam("zone", "CR").get("/api/bottlenecks").then().statusCode(200).body("$", hasSize(0));
        as("viewer").queryParam("minDays", 41).get("/api/bottlenecks").then().statusCode(200).body("$", hasSize(0));
        as("viewer").queryParam("limit", 1).get("/api/bottlenecks").then().statusCode(200).body("$", hasSize(1));
        as("viewer").queryParam("limit", 501).get("/api/bottlenecks").then().statusCode(400);
        as("viewer").queryParam("zone", "x' or 1=1").get("/api/bottlenecks").then().statusCode(400);
        as("viewer").queryParam("from", "2025-06").queryParam("to", "2025-05").get("/api/bottlenecks")
                .then().statusCode(400);
        as("viewer").get("/api/zones").then().statusCode(200).body("$", contains("CR", "NR"));
    }

    @Test
    void rankingIsPaged() {
        as("viewer").queryParam("limit", 1).queryParam("page", 1).get("/api/bottlenecks").then().statusCode(200)
                .header("X-Total-Count", "2").body("fromCode", contains("BBB"));
        as("viewer").queryParam("page", 7).get("/api/bottlenecks").then().statusCode(200).body("$", hasSize(0));
        as("viewer").queryParam("page", -1).get("/api/bottlenecks").then().statusCode(400);
    }

    @Test
    void sectionSeriesIsInclusive() {
        as("viewer").queryParam("from", "2025-05-01").queryParam("to", "2025-05-03").get("/api/sections/1/series")
                .then().statusCode(200).body("fromCode", is("AAA")).body("days", hasSize(3))
                .body("days[0].sumDelayAdded", is(10));
        as("viewer").get("/api/sections/99/series").then().statusCode(404);
    }

    @Test
    void summariesComeFromTheReportsAndNeedAToken() {
        given().get("/api/insights/concentration").then().statusCode(401);
        as("viewer").get("/api/insights/concentration").then().statusCode(200).body("top_10.share", is(0.25f));
        as("viewer").get("/api/insights/zones").then().statusCode(200).body("sections_left_out", is(1));
        as("viewer").get("/api/insights/months").then().statusCode(200).body("label", is("Pattern, not cause."));
    }

    @Test
    void sectionCardHasOnePlainSentenceAndDailyFigures() {
        as("viewer").get("/api/insights/cards/AAA/BBB").then().statusCode(200)
                .body("sentence", is("Between ALPHA and BETA, a train lost 5.0 minutes on average; delay was "
                        + "added on 99% of 120 days, based on 1,500 train runs by 7 different trains."))
                .body("daily", hasSize(40)).body("daily[0].trainRuns", is(2))
                .body("daily[0].minutesPerTrainRun", is(5.0f));
        // in the database but with no card: too small a sample, or flagged
        as("viewer").get("/api/insights/cards/BBB/CCC").then().statusCode(404);
        as("viewer").get("/api/insights/cards/CCC/AAA").then().statusCode(404);
        as("viewer").get("/api/insights/cards/aaa/BBB").then().statusCode(400);
    }

    @Test
    void trainLookup() {
        as("viewer").get("/api/trains/00961").then().statusCode(200)
                .body("train.name", is("TEST EXPRESS")).body("stops.code", contains("AAA", "BBB", "CCC"));
        as("viewer").queryParam("q", "test").get("/api/trains").then().statusCode(200)
                .body("trainNo", contains("00961"));
        as("viewer").get("/api/trains/99999").then().statusCode(404);
        as("viewer").get("/api/trains/961").then().statusCode(400);
    }

    private static Map<String, Object> forecast(String date, int target) {
        return Map.of("trainNo", "00961", "runDate", date, "targetStationNo", target,
                "observed", new Object[] {Map.of("stationNo", 1, "delayMin", 40)});
    }

    @Test
    void forecastUsesTheModel() {
        as("viewer").contentType(ContentType.JSON).body(forecast("2026-01-05", 3)).post("/api/forecast")
                .then().statusCode(200).body("source", is("model")).body("p50", is(12.5f)).body("p90", is(33.0f))
                .body("carryForward", is(40)).body("historicalMedian", is(4.0f))
                .body("disclaimer", containsString("not official"));
    }

    @Test
    void forecastFallsBackWhenTheModelFails() {
        as("viewer").contentType(ContentType.JSON).body(forecast("2030-01-05", 3)).post("/api/forecast")
                .then().statusCode(200).body("source", is("fallback")).body("p50", is(40.0f))
                .body("p90", is(40.0f));
    }

    @Test
    void forecastValidates() {
        as("viewer").contentType(ContentType.JSON).body(forecast("2026-01-05", 9)).post("/api/forecast")
                .then().statusCode(422);
        as("viewer").contentType(ContentType.JSON)
                .body(Map.of("trainNo", "00961", "runDate", "2026-01-05", "observed", new Object[] {}))
                .post("/api/forecast").then().statusCode(400);
    }

    @Test
    void onlyControllersMayRefresh() {
        as("viewer").post("/api/admin/refresh").then().statusCode(403);
        as("controller").post("/api/admin/refresh").then().statusCode(204);
    }

    @Test
    void metricsAreNotExposedByDefault() {
        given().get("/actuator/prometheus").then().statusCode(404);
    }

    @Test
    void healthAndApiDocsArePublic() {
        given().get("/actuator/health").then().statusCode(200).body("status", is("UP"));
        given().get("/v3/api-docs").then().statusCode(200).body("paths.'/api/forecast'", notNullValue());
    }
}
