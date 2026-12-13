package com.sectionpulse.api.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("sectionpulse")
public record AppProperties(Jwt jwt, Model model, Users users, Login login, Ranking ranking) {
    public record Jwt(String secret, int ttlMinutes) {}

    public record Model(String url, int connectTimeoutMs, int readTimeoutMs) {}

    public record Users(String viewerPassword, String controllerPassword) {}

    public record Login(int maxFailures, int windowSeconds) {}

    public record Ranking(int cacheTtlSeconds) {}
}
