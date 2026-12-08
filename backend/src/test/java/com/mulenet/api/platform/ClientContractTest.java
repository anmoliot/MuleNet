package com.mulenet.api.platform;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.mulenet.mlclient.model.ScoreRequest;
import com.mulenet.mlclient.model.ScoreResponse;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ClientContractTest {
    @Test void actualTransportPreservesSnapshotNodesAndGeneratedScoreWireContract() throws Exception {
        ObjectMapper json = new ObjectMapper().findAndRegisterModules();
        String account = "b".repeat(64), snapshot = "a".repeat(64), schema = "c".repeat(64);
        long asOf = 4_000_000_000L;
        var tokens = new ServiceTokens(java.util.UUID.randomUUID().toString().repeat(2),
            java.util.UUID.randomUUID().toString().repeat(2), java.util.UUID.randomUUID().toString().repeat(2));
        var client = new CandidateClient(tokens, json, "http://ml.invalid",
            new StageTelemetry(new io.micrometer.core.instrument.simple.SimpleMeterRegistry()));
        var transport = (org.springframework.web.client.RestTemplate)
            org.springframework.test.util.ReflectionTestUtils.getField(client, "transport");
        var server = org.springframework.test.web.client.MockRestServiceServer.bindTo(transport).build();
        server.expect(org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo("http://ml.invalid/v1/snapshots"))
            .andExpect(request -> {
                var document = json.readTree(((org.springframework.mock.http.client.MockClientHttpRequest) request).getBodyAsString());
                assertEquals(asOf, document.path("watermark").asLong());
                assertEquals(account, document.path("events").get(0).path("source").asText());
                assertEquals(asOf, document.path("events").get(0).path("ts").asLong());
                assertTrue(request.getHeaders().getFirst("Authorization").startsWith("Bearer "));
            })
            .andRespond(org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess(
                "{\"snapshot_id\":\"" + snapshot + "\"}", org.springframework.http.MediaType.APPLICATION_JSON));
        var response = json.createObjectNode().put("account_id", account).put("as_of", asOf)
            .put("probability", 0.2).put("model_version", "contract-fixture").put("feature_schema_hash", schema);
        server.expect(org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo("http://ml.invalid/v1/score"))
            .andExpect(request -> {
                var document = json.readTree(((org.springframework.mock.http.client.MockClientHttpRequest) request).getBodyAsString());
                assertEquals(account, document.path("account_id").asText());
                assertEquals(snapshot, document.path("snapshot_id").asText());
                assertEquals(asOf, document.path("as_of").asLong());
                assertEquals(4, document.size());
            })
            .andRespond(org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess(
                json.writeValueAsString(response), org.springframework.http.MediaType.APPLICATION_JSON));
        var event = json.createObjectNode().put("source", account).put("ts", asOf).put("amount", 10.0);
        assertEquals(0.2, client.score("fixture", account, asOf, "contract-test", asOf - 3600,
            java.util.List.of(event)).path("probability").asDouble());
        server.verify();
    }

    @Test void generatedRequestPreservesFieldsAndLongTimestamps() throws Exception {
        ObjectMapper json = new ObjectMapper().findAndRegisterModules();
        ScoreRequest request = new ScoreRequest().accountId("b".repeat(64)).asOf(4_000_000_000L)
            .snapshotId("a".repeat(64)).correlationId("contract-test");
        var document = json.readTree(json.writeValueAsString(request));
        assertEquals("b".repeat(64), document.path("account_id").asText());
        assertEquals(4_000_000_000L, document.path("as_of").asLong());
        assertEquals("contract-test", document.path("correlation_id").asText());
        assertEquals(4, document.size());
    }
}
