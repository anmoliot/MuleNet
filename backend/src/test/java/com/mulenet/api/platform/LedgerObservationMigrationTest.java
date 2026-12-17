package com.mulenet.api.platform;

import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class LedgerObservationMigrationTest {
    @Container static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:17.7-alpine")
        .withDatabaseName("ordering_upgrade").withUsername("migration").withPassword(UUID.randomUUID().toString());

    private long insert(JdbcTemplate db, String tenant, String id, long providedSequence) {
        return db.queryForObject("INSERT INTO platform_ledger(tenant,transaction_id,source_account,target_account,event_time,payload_hash,payload,observation_sequence) VALUES (?,?,?,?,?,?,?,?) RETURNING observation_sequence",
            Long.class, tenant, id, "b".repeat(64), "c".repeat(64), 10L, "d".repeat(64), "{}", providedSequence);
    }

    @Test void additiveUpgradePreservesBaselineAndAllocatesTransactionalTenantSequences() {
        var source = new DriverManagerDataSource(postgres.getJdbcUrl(), postgres.getUsername(), postgres.getPassword());
        var db = new JdbcTemplate(source);
        Flyway.configure().dataSource(source).target("5").load().migrate();
        db.update("INSERT INTO platform_tenants(tenant,watermark) VALUES ('legacy',10)");
        db.update("INSERT INTO platform_ledger(tenant,transaction_id,source_account,target_account,event_time,payload_hash,payload) VALUES (?,?,?,?,?,?,?)",
            "legacy", "a".repeat(64), "b".repeat(64), "c".repeat(64), 10L, "d".repeat(64), "{}");
        var unchanged = db.queryForMap("SELECT transaction_id,payload_hash,payload FROM platform_ledger WHERE tenant='legacy'");
        Flyway.configure().dataSource(source).load().migrate();
        assertEquals(unchanged, db.queryForMap("SELECT transaction_id,payload_hash,payload FROM platform_ledger WHERE tenant='legacy'"));
        assertEquals(0L, db.queryForObject("SELECT observation_sequence FROM platform_ledger WHERE tenant='legacy'", Long.class));
        assertEquals(0L, db.queryForObject("SELECT observation_sequence FROM platform_tenants WHERE tenant='legacy'", Long.class));
        assertEquals(1L, insert(db, "legacy", "e".repeat(64), 999L), "Only the database allocates observation order");
        assertThrows(org.springframework.dao.DataAccessException.class, () -> insert(db, "legacy", "a".repeat(64), 0));
        assertEquals(1L, db.queryForObject("SELECT observation_sequence FROM platform_tenants WHERE tenant='legacy'", Long.class));
        new TransactionTemplate(new DataSourceTransactionManager(source)).execute(status -> {
            assertEquals(2L, insert(db, "legacy", "f".repeat(64), 0));
            status.setRollbackOnly();
            return null;
        });
        assertEquals(1L, db.queryForObject("SELECT observation_sequence FROM platform_tenants WHERE tenant='legacy'", Long.class));
        assertEquals(0L, db.queryForObject("SELECT COUNT(*) FROM platform_ledger WHERE transaction_id=?", Long.class, "f".repeat(64)));
        assertEquals(2L, insert(db, "legacy", "f".repeat(64), 0));
        db.update("INSERT INTO platform_tenants(tenant) VALUES ('isolated')");
        assertEquals(1L, insert(db, "isolated", "a".repeat(64), 0));
        assertEquals(2L, db.queryForObject("SELECT observation_sequence FROM platform_tenants WHERE tenant='legacy'", Long.class));
    }
}
