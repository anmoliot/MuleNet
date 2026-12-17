package com.mulenet.api.platform;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.common.utils.Utils;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles({"platform", "demo"})
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EventOrderingIntegrationTest extends PlatformTestStack {
    @Autowired MockMvc http;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate db;
    @Autowired PlatformService platform;
    @Autowired PrivacyCodec privacy;
    @Autowired MeterRegistry meters;
    @Autowired @Qualifier("platformKafka") KafkaTemplate<String, String> producer;

    private String key(String source) { return "demo:" + privacy.token("demo", "account", source); }

    private int partition(String source) {
        return Utils.toPositive(Utils.murmur2(key(source).getBytes(StandardCharsets.UTF_8))) % 3;
    }

    private String ingest(String bearer, Payment payment) throws Exception {
        String response = http.perform(post("/api/v1/transactions").header("Authorization", bearer)
            .contentType("application/json").content(json.writeValueAsString(Map.of("transactions", List.of(payment)))))
            .andExpect(status().isAccepted()).andReturn().getResponse().getContentAsString();
        return json.readTree(response).path("transaction_ids").get(0).asText();
    }

    private List<JsonNode> results(String transaction) {
        return db.query("SELECT result FROM platform_decisions WHERE tenant='demo' AND transaction_id=? ORDER BY decision_id",
            (rs, index) -> platform.decode(rs.getString(1)), transaction);
    }

    private JsonNode snapshot(JsonNode result) throws Exception {
        String cacheKey = "mulenet:snapshot:" + PrivacyCodec.hash("demo") + ":" + result.path("snapshot_id").asText();
        var value = redis.execInContainer("redis-cli", "GET", cacheKey);
        assertEquals(0, value.getExitCode());
        return json.readTree(value.getStdout());
    }

    private Set<String> edgeIds(JsonNode context) {
        Set<String> ids = new HashSet<>();
        context.path("events").forEach(event -> ids.add(event.path("transaction_id").asText()));
        return ids;
    }

    private String envelope(String transaction) {
        return db.queryForObject("SELECT payload FROM platform_outbox WHERE kind='ingestion' AND event_id=?",
            String.class, PrivacyCodec.hash("demo:ingest:" + transaction));
    }

    @Test void crossPartitionLateObservationPreservesCausalSnapshotsAndEarlierDecisions() throws Exception {
        String login = http.perform(post("/api/v1/auth/login").contentType("application/json")
            .content(json.writeValueAsString(Map.of("username", "admin", "password", PASSWORDS.get("admin")))))
            .andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String bearer = "Bearer " + json.readTree(login).path("access_token").asText();
        String newerSource = "ordering-source-0";
        String olderSource = java.util.stream.IntStream.range(1, 1024).mapToObj(index -> "ordering-source-" + index)
            .filter(source -> partition(source) != partition(newerSource)).findFirst().orElseThrow();
        long earlier = Instant.now().getEpochSecond() - 120;
        String newer = ingest(bearer, new Payment("ordering-newer", newerSource, "ordering-hub", earlier + 60,
            49000., "INR", "TRANSFER", null, null));
        await().atMost(Duration.ofSeconds(30)).until(() -> results(newer).size() == 2);
        List<JsonNode> unchangedResults = results(newer);
        JsonNode unchangedSnapshot = snapshot(unchangedResults.get(0));
        assertEquals(Set.of(newer), edgeIds(unchangedSnapshot));

        String older = ingest(bearer, new Payment("ordering-older", olderSource, "ordering-hub", earlier,
            48000., "INR", "TRANSFER", null, null));
        await().atMost(Duration.ofSeconds(30)).until(() -> results(older).size() == 2);
        for (JsonNode result : results(older)) {
            assertFalse(result.path("degraded").asBoolean(), result.toString());
            assertTrue(result.path("out_of_order").asBoolean(), result.toString());
            assertEquals(60, result.path("event_time_lag_seconds").asLong());
            assertEquals(earlier + 60, result.path("event_time_frontier").asLong());
            assertEquals(earlier, result.path("as_of").asLong());
            assertEquals(2, result.path("context_observation_sequence").asLong());
            assertEquals("processed_ledger_prefix", result.path("context_knowledge_basis").asText());
            assertTrue(java.util.stream.StreamSupport.stream(result.path("reason_codes").spliterator(), false)
                .anyMatch(reason -> reason.path("code").asText().equals("OUT_OF_ORDER_OBSERVATION")));
            assertEquals(Set.of(older), edgeIds(snapshot(result)), "No later-time edge may enter an earlier feature snapshot");
        }
        assertEquals(unchangedResults, results(newer), "Recorded decisions must not be retrospectively rewritten");
        assertEquals(unchangedSnapshot, snapshot(unchangedResults.get(0)), "Original cache snapshots remain immutable");
        assertEquals(earlier + 60, db.queryForObject("SELECT watermark FROM platform_tenants WHERE tenant='demo'", Long.class));

        String next = ingest(bearer, new Payment("ordering-next", newerSource, "ordering-hub", earlier + 90,
            100., "INR", "TRANSFER", null, null));
        await().atMost(Duration.ofSeconds(30)).until(() -> results(next).size() == 2);
        for (JsonNode result : results(next)) {
            assertFalse(result.path("degraded").asBoolean(), result.toString());
            assertFalse(result.path("out_of_order").asBoolean());
            assertEquals(3, result.path("context_observation_sequence").asLong());
            assertEquals(Set.of(older, newer, next), edgeIds(snapshot(result)));
        }
        assertEquals(List.of(newer), db.queryForList(
            "SELECT transaction_id FROM platform_ledger WHERE tenant='demo' AND event_time<=? AND observation_sequence<=? ORDER BY event_time,transaction_id",
            String.class, earlier + 60, 1), "An earlier decision's knowledge prefix remains reconstructible after late arrival");

        var newerMetadata = producer.send("mulenet.transactions", key(newerSource), envelope(newer)).get(10, TimeUnit.SECONDS).getRecordMetadata();
        var olderMetadata = producer.send("mulenet.transactions", key(olderSource), envelope(older)).get(10, TimeUnit.SECONDS).getRecordMetadata();
        assertNotEquals(newerMetadata.partition(), olderMetadata.partition(), "Exercise real account-keyed Kafka partitions");
        await().atMost(Duration.ofSeconds(15)).until(() -> meters.get("mulenet.ingestion.duplicates").counter().count() >= 2);
        assertEquals(3L, db.queryForObject("SELECT COUNT(*) FROM platform_ledger WHERE tenant='demo'", Long.class));
        assertEquals(3L, db.queryForObject("SELECT observation_sequence FROM platform_tenants WHERE tenant='demo'", Long.class));
        assertEquals(6, platform.decisions("demo").size());
        assertEquals(1., meters.get("mulenet.ingestion.out_of_order").counter().count());
        assertThrows(org.springframework.dao.DataAccessException.class,
            () -> db.update("UPDATE platform_ledger SET observation_sequence=100 WHERE tenant='demo'"));
        assertThrows(org.springframework.dao.DataAccessException.class,
            () -> db.update("DELETE FROM platform_ledger WHERE tenant='demo'"));
        String previous = "GENESIS";
        for (Map<String, Object> row : platform.auditEntries("demo")) {
            assertEquals(previous, row.get("previous_hash"));
            assertEquals(PrivacyCodec.hash(previous + "\n" + row.get("payload")), row.get("entry_hash"));
            previous = (String) row.get("entry_hash");
        }
    }
}
