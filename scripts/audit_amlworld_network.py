"""Audit full-network split feasibility, never substitute it for model evaluation."""

import argparse
import json
import random
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml_service"))
from mulenet_core.io import canonical_json, iter_amlworld

from scripts.download_data import file_hash


def component_support(counts):
    """Bound the number of partitions with >=2 positives, ignoring negative and size constraints."""
    histogram = Counter(counts)
    singles = histogram[1]
    multiple = sum(n for hits, n in histogram.items() if hits >= 2)
    # Each multi-positive component can support only one partition. Every other
    # supported partition consumes at least two distinct single-positive components.
    bound = multiple + singles // 2
    return {
        "components_by_positive_row_count": {str(k): histogram[k] for k in sorted(histogram)},
        "positive_components": singles + multiple,
        "minimum_positive_rows_per_partition": 2,
        "required_partitions": 3,
        "positive_support_upper_bound": bound,
        "all_whole_component_splits_ruled_out": bound < 3,
        "interpretation": "Necessary condition only; meeting the bound does not prove a feasible split",
    }


def inspect_network(events, *, currency="USD", horizon=86400, seed=42):
    if horizon <= 0:
        raise ValueError("A positive future label horizon is required")
    union = nx.utils.UnionFind()
    ring_members, first_seen, positives = {}, {}, defaultdict(list)
    start, end, rows, scoped_rows, flagged = None, None, 0, 0, 0
    for event in events:
        rows += 1
        start = event.ts if start is None else min(start, event.ts)
        end = event.ts if end is None else max(end, event.ts)
        union.union(event.source, event.target)
        if event.ring_id:
            prior = ring_members.setdefault(event.ring_id, event.source)
            union.union(prior, event.source)
        if event.currency != currency:
            continue
        scoped_rows += 1
        if event.fraud is None:
            raise ValueError("Unknown future labels cannot be treated as negative")
        flagged += int(event.fraud)
        for node in {event.source, event.target}:
            first_seen[node] = min(first_seen.get(node, event.ts), event.ts)
            if event.fraud:
                positives[node].append(event.ts)
    if not rows or not scoped_rows:
        raise ValueError("Nonempty input and selected currency are required")
    components = sorted(tuple(sorted(component)) for component in union.to_sets())
    component_count = len(components)
    largest = max(map(len, components))
    random.Random(seed).shuffle(components)
    train_index = max(1, min(component_count - 2, int(component_count * 0.6)))
    val_index = max(train_index + 1, min(component_count - 1, int(component_count * 0.8)))
    assignment = {
        node: "train" if i < train_index else "val" if i < val_index else "test"
        for i, component in enumerate(components)
        for node in component
    }
    first_by_part = {part: [] for part in ("train", "val", "test")}
    for node, timestamp in first_seen.items():
        first_by_part[assignment[node]].append(timestamp)
    for values in first_by_part.values():
        values.sort()
    for values in positives.values():
        values.sort()
    balance = {
        split: {part: {"n": 0, "positives": 0} for part in ("train", "val", "test", "purged")}
        for split in ("temporal", "entity")
    }
    train_end, val_end = int(start + (end - start) * 0.6), int(start + (end - start) * 0.8)
    snapshots = []
    component_hits = Counter()
    for as_of in range(start + 86400 + 7200, end - horizon, 86400):
        label_end = as_of + horizon
        part = (
            "train"
            if label_end < train_end
            else "val"
            if as_of >= train_end and label_end < val_end
            else "test"
            if as_of >= val_end
            else "purged"
        )
        counts = {name: bisect_right(values, as_of) for name, values in first_by_part.items()}
        hits = dict.fromkeys(first_by_part, 0)
        for node, timestamps in positives.items():
            if first_seen[node] <= as_of and bisect_right(timestamps, label_end) > bisect_right(timestamps, as_of):
                hits[assignment[node]] += 1
                component_hits[union[node]] += 1
        for name in first_by_part:
            balance["entity"][name]["n"] += counts[name]
            balance["entity"][name]["positives"] += hits[name]
        balance["temporal"][part]["n"] += sum(counts.values())
        balance["temporal"][part]["positives"] += sum(hits.values())
        snapshots.append(as_of)
    splits = {}
    for split, groups in balance.items():
        feasible = all(
            groups[name]["positives"] >= 2 and groups[name]["n"] - groups[name]["positives"] >= 2
            for name in ("train", "val", "test")
        )
        if split == "entity" and component_count < 3:
            feasible = False
        splits[split] = {
            "class_balance": groups,
            "class_feasible": feasible,
            "performance": None,
            "status": "pending_full_network_features_and_models" if feasible else "not_estimable",
            "reason": "Class balance alone does not validate features or a model"
            if feasible
            else "Fixed split has insufficient independent components or positive/negative examples; no label-based retuning",
        }
    return {
        "scope": "Full-file topology and future-label split audit, NOT model-performance evaluation",
        "data_provenance": "synthetic",
        "currency": currency,
        "seed": seed,
        "transactions": rows,
        "currency_transactions": scoped_rows,
        "currency_flagged_transactions": flagged,
        "all_currency_accounts": len(union.parents),
        "currency_accounts": len(first_seen),
        "all_currency_weak_components": component_count,
        "entity_support": component_support(component_hits[union[c[0]]] for c in components),
        "largest_component_accounts": largest,
        "largest_component_account_fraction": largest / len(union.parents),
        "entity_assignment": "Same sorted whole-component seeded shuffle as mulenet_core.splits; all currencies preserve entity isolation",
        "observation_bounds": [start, end],
        "as_of_points": snapshots,
        "label_horizon_seconds": horizon,
        "splits": splits,
        "performance": None,
        "limitations": [
            "No features extracted, models trained, thresholds selected, or AUC measured",
            "Labels only concern the selected currency; no exchange-rate conversion",
            "Whole-network component membership uses all periods solely for entity isolation, never as a feature",
        ],
    }


def entity_report(audit, frozen):
    current = audit.copy()
    support = current.pop("entity_support")
    if current != frozen:
        raise ValueError("Full network replay disagrees with the frozen audit; refusing to change the cohort")
    entity = current["splits"]["entity"]
    histogram = support["components_by_positive_row_count"]
    if sum(histogram.values()) != current["all_currency_weak_components"] or sum(
        int(k) * count for k, count in histogram.items()
    ) != sum(part["positives"] for part in entity["class_balance"].values()):
        raise ValueError("Component counts disagree with the fixed split")
    return {
        **{
            key: current[key]
            for key in (
                "variant",
                "source_sha256",
                "data_provenance",
                "currency",
                "seed",
                "as_of_points",
                "label_horizon_seconds",
                "transactions",
                "entity_assignment",
                "all_currency_weak_components",
            )
        },
        "split": "entity",
        "scope": "Full-file component support for future-positive account/as-of rows, not model performance",
        **entity,
        **support,
    }


def audit_variant(path, variant, receipt, reports, *, verify_entity):
    report = inspect_network(iter_amlworld(path))
    if file_hash(path) != receipt["sha256"]:
        raise ValueError("Source changed during streaming audit")
    report.update(variant=variant, source_sha256=receipt["sha256"])
    target = reports / f"amlworld-full-network-{variant}.json"
    if verify_entity:
        report = entity_report(report, json.loads(target.read_bytes()))
        target = reports / f"metrics-amlworld-{variant}-entity.json"
    else:
        report.pop("entity_support")
    target.write_bytes(canonical_json(report))
    return report


def main():
    from scripts.reproduce import benchmark_input

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["HI-Small", "LI-Small"], required=True)
    parser.add_argument(
        "--verify-entity", action="store_true", help="Replay the frozen cohort and report component support"
    )
    args = parser.parse_args()
    path, receipt = benchmark_input("amlworld", args.variant)
    report = audit_variant(path, args.variant, receipt, ROOT / "reports", verify_entity=args.verify_entity)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
