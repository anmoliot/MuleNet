package com.mulenet.api.platform;

import com.nimbusds.jwt.JWTClaimsSet;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("platform")
public class ServiceTokens {
    private final byte[] key;
    private final byte[] streamKey;
    private final byte[] ingestionKey;
    public ServiceTokens(@Value("${mulenet.service-secret}") String secret,
                          @Value("${mulenet.stream-secret}") String streamSecret,
                          @Value("${mulenet.ingestion-secret}") String ingestionSecret) {
        if (new java.util.HashSet<>(java.util.List.of(secret, streamSecret, ingestionSecret)).size() != 3 ||
            java.util.List.of(secret, streamSecret, ingestionSecret).stream().anyMatch(s -> s.getBytes(StandardCharsets.UTF_8).length < 48))
            throw new IllegalArgumentException("Independent unique purpose-separated signing secrets required");
        key = secret.getBytes(StandardCharsets.UTF_8);
        streamKey = streamSecret.getBytes(StandardCharsets.UTF_8);
        ingestionKey = ingestionSecret.getBytes(StandardCharsets.UTF_8);
    }
    public String ml(String tenant) {
        Instant now = Instant.now();
        return issue("mulenet-ml", "backend", UUID.randomUUID().toString(), now, now.plusSeconds(30), key,
            Map.of("tenant", tenant, "scope", "score cache"));
    }
    public String ingestion(String tenant, String eventId, String body) {
        Instant now = Instant.now();
        return issue("mulenet-ingestion", "ingestion", eventId, now, now.plusSeconds(86400), ingestionKey,
            Map.of("tenant", tenant, "body", body));
    }
    public String metrics(String tenant) {
        Instant now = Instant.now();
        return issue("mulenet-ml", "backend", UUID.randomUUID().toString(), now, now.plusSeconds(30), key,
            Map.of("tenant", tenant, "scope", "metrics"));
    }
    public JWTClaimsSet verifyIngestion(String token) { return verifyIngestion(token, false); }
    public JWTClaimsSet verifyIngestionForReplay(String token) { return verifyIngestion(token, true); }
    private JWTClaimsSet verifyIngestion(String token, boolean allowExpired) {
        JWTClaimsSet claims = SignedJwtTokens.verify(token, ingestionKey);
        Date issued = claims.getIssueTime();
        Date expiry = claims.getExpirationTime();
        if (!"mulenet-backend".equals(claims.getIssuer()) || !claims.getAudience().contains("mulenet-ingestion") ||
            !"ingestion".equals(claims.getSubject()) || claims.getJWTID() == null ||
            !(claims.getClaim("tenant") instanceof String tenant) || !tenant.matches("[a-zA-Z0-9_-]{1,64}") ||
            !(claims.getClaim("body") instanceof String) || issued == null || expiry == null ||
            expiry.before(issued) || expiry.getTime() - issued.getTime() > 86400000L ||
            issued.after(new Date(System.currentTimeMillis() + 3000)) ||
            (!allowExpired && !expiry.after(new Date()))) {
            throw new IllegalArgumentException("Invalid ingestion claims or clock");
        }
        return claims;
    }
    public String stream(String tenant, String subject, java.util.List<String> roles, Instant expires) {
        Instant now = Instant.now();
        return issue("mulenet-sse", subject, UUID.randomUUID().toString(), now, expires, streamKey,
            Map.of("tenant", tenant, "roles", roles, "scope", "sse"));
    }

    private static String issue(String audience, String subject, String id, Instant now, Instant expiry,
                                byte[] signingKey, Map<String, Object> extraClaims) {
        JWTClaimsSet.Builder claims = new JWTClaimsSet.Builder().issuer("mulenet-backend").audience(audience)
            .subject(subject).jwtID(id).issueTime(Date.from(now)).expirationTime(Date.from(expiry));
        extraClaims.forEach(claims::claim);
        return SignedJwtTokens.sign(claims.build(), signingKey);
    }
}
