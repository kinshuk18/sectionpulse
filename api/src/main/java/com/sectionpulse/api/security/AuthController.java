package com.sectionpulse.api.security;

import com.sectionpulse.api.config.AppProperties;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    public record LoginRequest(@NotBlank @Size(max = 50) String username, @NotBlank @Size(max = 72) String password) {}

    public record LoginResponse(String token, String role, Instant expiresAt) {}

    private final AuthenticationManager auth;
    private final JwtEncoder encoder;
    private final AppProperties props;

    private final LoginRateLimiter limiter;

    private final MeterRegistry meters;

    AuthController(AuthenticationManager auth, JwtEncoder encoder, AppProperties props, LoginRateLimiter limiter,
                   MeterRegistry meters) {
        this.meters = meters;
        this.limiter = limiter;
        this.auth = auth;
        this.encoder = encoder;
        this.props = props;
    }

    @PostMapping("/login")
    LoginResponse login(@Valid @RequestBody LoginRequest req, HttpServletRequest http) {
        String client = http.getRemoteAddr();
        long wait = limiter.acquire(client);
        if (wait > 0) {
            count("blocked");
            throw new TooManyLoginAttempts(wait);
        }
        Authentication user;
        try {
            user = auth.authenticate(new UsernamePasswordAuthenticationToken(req.username(), req.password()));
        } catch (AuthenticationException e) {
            count("failure");
            throw e;
        }
        limiter.release(client);
        count("success");
        String role = user.getAuthorities().iterator().next().getAuthority().replace("ROLE_", "");
        Instant now = Instant.now().truncatedTo(ChronoUnit.SECONDS);
        Instant expires = now.plus(props.jwt().ttlMinutes(), ChronoUnit.MINUTES);
        JwtClaimsSet claims = JwtClaimsSet.builder().issuer(SecurityConfig.ISSUER).subject(user.getName())
                .issuedAt(now).expiresAt(expires).claim("role", role).build();
        String token = encoder.encode(JwtEncoderParameters.from(
                JwsHeader.with(MacAlgorithm.HS256).build(), claims)).getTokenValue();
        return new LoginResponse(token, role, expires);
    }

    private void count(String outcome) {
        meters.counter("sectionpulse.login", "outcome", outcome).increment();
    }
}
