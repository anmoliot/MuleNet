package com.mulenet.api.platform;

import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.node.*;
import com.github.dockerjava.api.model.*;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.*;
import org.testcontainers.Testcontainers;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.images.builder.Transferable;
import org.testcontainers.junit.jupiter.Container;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("platform")
@org.testcontainers.junit.jupiter.Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OidcBrowserTest extends PlatformTestStack {
    static final ObjectMapper JSON = new ObjectMapper();
    static final String ADMIN_PASSWORD = UUID.randomUUID().toString() + UUID.randomUUID();
    static final String UI = "http://127.0.0.1:5182";
    @Container static GenericContainer<?> keycloak = new GenericContainer<>("quay.io/keycloak/keycloak:26.8.2")
        .withNetwork(NETWORK).withExposedPorts(8080)
        .withEnv("KC_BOOTSTRAP_ADMIN_USERNAME", "fixture-admin").withEnv("KC_BOOTSTRAP_ADMIN_PASSWORD", ADMIN_PASSWORD)
        .withCommand("start-dev", "--import-realm", "--hostname-strict=false")
        .withCopyToContainer(Transferable.of(realm()), "/opt/keycloak/data/import/realm.json")
        .waitingFor(Wait.forHttp("/realms/mulenet/.well-known/openid-configuration").forPort(8080))
        .withStartupTimeout(Duration.ofMinutes(3));

    @LocalServerPort int port;
    @Autowired PlatformService platform;

    static byte[] realm() {
        try {
            ObjectNode realm = (ObjectNode) JSON.readTree(Files.readString(Path.of("../KeycloakRealm.json")));
            ObjectNode client = (ObjectNode) realm.withArray("clients").get(0);
            client.set("redirectUris", JSON.valueToTree(List.of(UI + "/auth/callback")));
            client.set("webOrigins", JSON.valueToTree(List.of(UI)));
            ((ObjectNode) client.path("attributes")).put("post.logout.redirect.uris", UI + "/auth/logout-callback");
            ArrayNode users = realm.putArray("users");
            PASSWORDS.forEach((role, password) -> {
                ObjectNode user = users.addObject().put("username", role).put("enabled", true)
                    .put("firstName", "Research").put("lastName", role).put("email", role + "@fixture.invalid").put("emailVerified", true);
                user.set("realmRoles", JSON.valueToTree(List.of(role)));
                user.putObject("attributes").set("tenant", JSON.valueToTree(List.of("oidc-test")));
                user.putArray("credentials").addObject().put("type", "password").put("value", password).put("temporary", false);
            });
            return JSON.writeValueAsBytes(realm);
        } catch (Exception failure) { throw new ExceptionInInitializerError(failure); }
    }

    static String issuerOrigin() { return "http://127.0.0.1:" + keycloak.getMappedPort(8080); }

    @DynamicPropertySource static void oidcProperties(DynamicPropertyRegistry registry) {
        registry.add("mulenet.oidc-issuer", () -> issuerOrigin() + "/realms/mulenet");
        registry.add("mulenet.oidc-jwks-uri", () -> issuerOrigin() + "/realms/mulenet/protocol/openid-connect/certs");
        registry.add("mulenet.allow-insecure-local-oidc", () -> true);
        registry.add("mulenet.cors-origins", () -> UI);
    }

    private HttpResponse<String> send(HttpRequest request) throws Exception {
        return HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build().send(request, HttpResponse.BodyHandlers.ofString());
    }

    private void configureTenantProfileAndCheckPasswordGrant() throws Exception {
        var admin = send(HttpRequest.newBuilder(URI.create(issuerOrigin() + "/realms/master/protocol/openid-connect/token"))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString("grant_type=password&client_id=admin-cli&username=fixture-admin&password=" + URLEncoder.encode(ADMIN_PASSWORD, StandardCharsets.UTF_8))).build());
        assertEquals(200, admin.statusCode(), "Ephemeral identity-provider administration failed");
        String bearer = "Bearer " + JSON.readTree(admin.body()).path("access_token").asText();
        URI profile = URI.create(issuerOrigin() + "/admin/realms/mulenet/users/profile");
        var current = send(HttpRequest.newBuilder(profile).header("Authorization", bearer).GET().build());
        assertEquals(200, current.statusCode());
        ObjectNode config = (ObjectNode) JSON.readTree(current.body());
        ArrayNode attributes = JSON.createArrayNode();
        config.path("attributes").forEach(attribute -> { if (!attribute.path("name").asText().equals("tenant")) attributes.add(attribute); });
        ObjectNode tenant = attributes.addObject().put("name", "tenant").put("multivalued", false);
        tenant.set("permissions", JSON.valueToTree(Map.of("view", List.of("admin"), "edit", List.of("admin"))));
        tenant.set("validations", JSON.valueToTree(Map.of("pattern", Map.of("pattern", "^[a-zA-Z0-9_-]{1,64}$"))));
        config.set("attributes", attributes); config.putNull("unmanagedAttributePolicy");
        assertEquals(200, send(HttpRequest.newBuilder(profile).header("Authorization", bearer).header("Content-Type", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(config))).build()).statusCode());
        var persisted = JSON.readTree(send(HttpRequest.newBuilder(profile).header("Authorization", bearer).GET().build()).body());
        assertTrue(persisted.path("unmanagedAttributePolicy").isNull() || persisted.path("unmanagedAttributePolicy").isMissingNode());
        assertTrue(java.util.stream.StreamSupport.stream(persisted.path("attributes").spliterator(), false)
            .anyMatch(attribute -> attribute.path("name").asText().equals("tenant") && attribute.path("permissions").equals(tenant.path("permissions"))));
        for (String role : PASSWORDS.keySet()) {
            var users = send(HttpRequest.newBuilder(URI.create(issuerOrigin() + "/admin/realms/mulenet/users?exact=true&username=" + role))
                .header("Authorization", bearer).GET().build());
            assertEquals(200, users.statusCode());
            ObjectNode user = (ObjectNode) JSON.readTree(users.body()).get(0);
            user.withObject("attributes").set("tenant", JSON.valueToTree(List.of("oidc-test")));
            URI userUri = URI.create(issuerOrigin() + "/admin/realms/mulenet/users/" + user.path("id").asText());
            assertEquals(204, send(HttpRequest.newBuilder(userUri).header("Authorization", bearer).header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(user))).build()).statusCode());
            var stored = JSON.readTree(send(HttpRequest.newBuilder(userUri).header("Authorization", bearer).GET().build()).body());
            assertEquals("oidc-test", stored.path("attributes").path("tenant").path(0).asText());
        }
        var denied = send(HttpRequest.newBuilder(URI.create(issuerOrigin() + "/realms/mulenet/protocol/openid-connect/token"))
            .header("Content-Type", "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString("grant_type=password&client_id=mulenet-ui&username=analyst&password=" + URLEncoder.encode(PASSWORDS.get("analyst"), StandardCharsets.UTF_8))).build());
        assertEquals(400, denied.statusCode());
        assertEquals("unauthorized_client", JSON.readTree(denied.body()).path("error").asText());
    }

    @Test void realKeycloakPkceNginxRolesReviewLogoutAndCallbackRejection() throws Exception {
        configureTenantProfileAndCheckPasswordGrant();
        var authConfig = send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/v1/auth/config")).GET().build());
        assertEquals("oidc", JSON.readTree(authConfig.body()).path("mode").asText());
        long time = Instant.now().getEpochSecond();
        platform.enqueue("oidc-test", "oidc-fixture", List.of(new Payment("oidc-healthy", "oidc-source", "oidc-target", time, 49000., "INR", "TRANSFER", null, null)));
        await().atMost(Duration.ofSeconds(50)).until(() -> platform.decisions("oidc-test").size() == 2);
        for (var row : platform.decisions("oidc-test")) assertFalse(JSON.readTree((String) row.get("result")).path("degraded").asBoolean());
        ml.stop();
        platform.enqueue("oidc-test", "oidc-fixture", List.of(new Payment("oidc-held", "oidc-source", "oidc-next", time + 1, 100., "INR", "TRANSFER", null, null)));
        await().atMost(Duration.ofSeconds(50)).until(() -> platform.decisions("oidc-test").size() == 4);
        var held = platform.decisions("oidc-test").stream().filter(row -> platform.decode((String) row.get("result")).path("degraded").asBoolean()).toList();
        assertEquals(2, held.size());
        int policyVersion = ((Number) platform.policy("oidc-test").get("version")).intValue();
        Testcontainers.exposeHostPorts(port);
        try (GenericContainer<?> frontend = new GenericContainer<>("mulenet/frontend:local")
            .withNetwork(NETWORK).withAccessToHost(true).withExposedPorts(8080)
            .withEnv("MULENET_OIDC_BROWSER_ORIGIN", issuerOrigin())
            .withEnv("MULENET_ALLOW_LOCAL_TEST_UPSTREAM", "true")
            .withEnv("MULENET_BACKEND_ORIGIN", "http://host.testcontainers.internal:" + port)
            .withTmpFs(Map.of("/tmp", "rw,nosuid,size=32m"))
            .withCreateContainerCmdModifier(command -> command.getHostConfig().withReadonlyRootfs(true)
                .withCapDrop(Capability.ALL).withSecurityOpts(List.of("no-new-privileges:true"))
                .withPortBindings(new PortBinding(Ports.Binding.bindIpAndPort("127.0.0.1", 5182), new ExposedPort(8080))))
            .waitingFor(Wait.forHttp("/build-manifest.json").forPort(8080))) {
            frontend.start();
            assertEquals("101:101", frontend.getContainerInfo().getConfig().getUser());
            Map<String, Object> fixture = Map.of("authentication", "oidc", "backend", "http://127.0.0.1:" + port,
                "frontend", UI, "issuer_origin", issuerOrigin(), "passwords", PASSWORDS,
                "decisions", Map.of("desktop", held.get(0).get("decision_id"), "mobile", held.get(1).get("decision_id")));
            ProcessBuilder command = new ProcessBuilder(System.getenv().getOrDefault("MULENET_BROWSER_NODE", "node"), "scripts/run-platform-browser.mjs")
                .directory(Path.of(System.getenv().getOrDefault("MULENET_BROWSER_FRONTEND_DIR", "../frontend")).toFile())
                .redirectErrorStream(true).redirectOutput(Path.of("../.tools/oidc-browser-driver.log").toFile());
            command.environment().put("MULENET_BROWSER_SOURCE_DIR", Path.of("../frontend").toAbsolutePath().normalize().toString());
            Process child = command.start();
            try (var output = child.getOutputStream()) { output.write(JSON.writeValueAsBytes(fixture)); }
            if (!child.waitFor(400, TimeUnit.SECONDS)) {
                child.descendants().forEach(handle -> handle.destroyForcibly()); child.destroyForcibly();
                throw new AssertionError("OIDC browser acceptance timed out");
            }
            assertEquals(0, child.exitValue(), "Real OIDC browser acceptance failed; see redacted receipt");
            assertTrue(JSON.readTree(Files.readString(Path.of("../reports/frontend-oidc.json"))).path("pass").asBoolean());
            for (var row : held) assertEquals("RELEASED", platform.decision("oidc-test", (String) row.get("decision_id")).get("status"));
            assertEquals(policyVersion + 2, ((Number) platform.policy("oidc-test").get("version")).intValue());
        }
    }
}
