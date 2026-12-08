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
