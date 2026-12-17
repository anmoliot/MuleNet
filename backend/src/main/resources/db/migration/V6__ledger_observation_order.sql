ALTER TABLE platform_tenants
    ADD COLUMN observation_sequence BIGINT NOT NULL DEFAULT 0 CHECK (observation_sequence >= 0);

-- Zero denotes rows already present at migration, not a reconstructed arrival order.
ALTER TABLE platform_ledger
    ADD COLUMN observation_sequence BIGINT NOT NULL DEFAULT 0 CHECK (observation_sequence >= 0);
CREATE UNIQUE INDEX platform_ledger_observation_order
    ON platform_ledger(tenant, observation_sequence) WHERE observation_sequence > 0;

CREATE FUNCTION platform_observe_ledger_input() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, public AS $$
BEGIN
    UPDATE public.platform_tenants
        SET observation_sequence = observation_sequence + 1
        WHERE tenant = NEW.tenant
        RETURNING observation_sequence INTO NEW.observation_sequence;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'An existing tenant is required for ledger observation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER platform_ledger_observation_order BEFORE INSERT ON platform_ledger
    FOR EACH ROW EXECUTE FUNCTION platform_observe_ledger_input();

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mulenet_runtime') THEN
        REVOKE UPDATE,DELETE ON platform_ledger FROM mulenet_runtime;
    END IF;
END $$;
