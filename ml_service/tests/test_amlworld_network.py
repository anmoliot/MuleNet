from itertools import product

import pytest
from mulenet_core.io import iter_amlworld, load_amlworld
from simulation.generator import SimulationConfig, generate
from test_platform_tools import module
from training.experiment import preflight_splits


def test_streamed_full_network_balance_matches_reference_split():
    data = generate(SimulationConfig(components=6, accounts_per_component=10, days=18, noise_events_per_day=2))
    result = module("audit_amlworld_network").inspect_network(iter(data.transactions), currency="INR")
    for name in ("temporal", "entity"):
        split, _, _ = preflight_splits(data, name, horizon=86400, currency="INR")
        for part in ("train", "val", "test", "purged"):
            rows = getattr(split, part)
            assert result["splits"][name]["class_balance"][part] == {
                "n": len(rows),
                "positives": sum(row.label for row in rows),
            }
    assert result["performance"] is None
    assert result["transactions"] == len(data.transactions)
    assert result["all_currency_accounts"] == len(data.accounts)
    result.update(variant="fixture", source_sha256="fixture")
    frozen = {k: v for k, v in result.items() if k != "entity_support"}
    make_report = module("audit_amlworld_network").entity_report
    assert make_report(result, frozen)["performance"] is None
    with pytest.raises(ValueError, match="frozen audit"):
        make_report(result, dict(frozen, seed=999))
    with pytest.raises(ValueError, match="Component counts"):
        make_report(dict(result, entity_support={"components_by_positive_row_count": {"0": 1}}), frozen)


def test_component_bound_matches_exhaustive_positive_support():
    support = module("audit_amlworld_network").component_support
    for counts in product(range(4), repeat=4):
        possible = False
        for assignment in product(range(3), repeat=len(counts)):
            totals = [0, 0, 0]
            for part, rows in zip(assignment, counts, strict=True):
                totals[part] += rows
            if min(totals) >= 2:
                possible = True
                break
        result = support(counts)
        assert result["all_whole_component_splits_ruled_out"] == (not possible)
        assert result["positive_components"] == sum(n > 0 for n in counts)


def test_component_support_counts_only_future_labels_and_unions_other_currencies():
    from mulenet_core.schema import Transaction

    def edge(i, source, target, ts, fraud=False, currency="USD"):
        return Transaction(
            transaction_id=str(i),
            source=source,
            target=target,
            ts=ts,
            amount=1.0,
            kind="TRANSFER",
            currency=currency,
            fraud=fraud,
        )

    cutoff = 86400 + 7200
    events = [
        edge(1, "a", "b", 1),
        edge(2, "c", "d", 1),
        edge(3, "e", "f", 1),
        edge(4, "e", "f", cutoff + 1, True),
        edge(5, "a", "b", cutoff + 2, True),
        edge(6, "a", "b", cutoff + 3, True),
        edge(7, "c", "d", cutoff + 86401, True),
        edge(8, "b", "c", cutoff + 86402, currency="EUR"),
    ]
    inspect = module("audit_amlworld_network").inspect_network
    result = inspect(iter(events))
    assert result["as_of_points"] == [cutoff + 1]
    assert result["entity_support"]["components_by_positive_row_count"] == {"0": 1, "4": 1}
    assert inspect(reversed(events), seed=17)["entity_support"] == result["entity_support"]


def test_stream_rejects_empty_missing_currency_and_invalid_horizon():
    inspect = module("audit_amlworld_network").inspect_network
    with pytest.raises(ValueError, match="Nonempty"):
        inspect([])
    with pytest.raises(ValueError, match="positive"):
        inspect([], horizon=0)


def test_amlworld_stream_validates_rows_without_changing_loader_contract(tmp_path):
    path = tmp_path / "fixture.csv"
    header = "Timestamp,From Bank,Account,To Bank,Account,Amount Received,Receiving Currency,Amount Paid,Payment Currency,Payment Format,Is Laundering\n"
    path.write_text(header + "2022/09/01 00:00,1,a,2,b,10,US Dollar,10,US Dollar,ACH,1\n")
    assert tuple(iter_amlworld(path)) == load_amlworld(path)
    path.write_text(header + "malformed\n")
    with pytest.raises(ValueError, match="Malformed"):
        tuple(iter_amlworld(path))
