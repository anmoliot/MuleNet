"""Render measured README values from report JSON; --check never changes files."""

import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def number(value):
    if value is None:
        return "not estimable"
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("Report contains a nonfinite or nonnumeric measurement")
    return f"{value:.4f}"


def estimate(model, key):
    point = model["metrics"][key]
    value, interval = point["value"], point["ci95"]
    method = "bootstrap"
    exact = model.get("exact_binomial_ci95", {}).get(key)
    if interval and interval[0] == interval[1] and exact:
        interval, method = exact, "exact binomial"
    if value is None:
        return {"value": None, "ci95": None, "interval_method": method}
    number(value)
    if interval is None or len(interval) != 2:
        raise ValueError("A measured value must carry its uncertainty interval")
    for bound in interval:
        number(bound)
    if not interval[0] <= value <= interval[1]:
        raise ValueError("Point estimate lies outside its reported interval")
    return {"value": value, "ci95": interval, "interval_method": method}


def cell(measurement):
    if measurement["value"] is None:
        return "not estimable"
    low, high = measurement["ci95"]
    suffix = " exact" if measurement["interval_method"] == "exact binomial" else ""
    return f"{number(measurement['value'])} [{number(low)}, {number(high)}]{suffix}"


def entity_row(report, frozen, variant):
    split = frozen["splits"]["entity"]
    if (
        report["variant"] != variant
        or frozen["variant"] != variant
        or report["split"] != "entity"
        or report["status"] != "not_estimable"
        or report["performance"] is not None
        or report["class_feasible"]
        or any(report[k] != v for k, v in split.items())
        or any(
            report[k] != frozen[k]
            for k in (
                "source_sha256",
                "seed",
                "currency",
                "label_horizon_seconds",
                "as_of_points",
                "transactions",
                "entity_assignment",
                "all_currency_weak_components",
                "data_provenance",
            )
        )
    ):
        raise ValueError("Entity report differs from frozen AMLworld cohort or asserts unsupported performance")
    counts = report["components_by_positive_row_count"]
    balance = report["class_balance"]
    positives = [balance[name]["positives"] for name in ("train", "val", "test")]
    supported = sum(n for hits, n in counts.items() if int(hits) >= 2) + counts.get("1", 0) // 2
    if (
        sum(counts.values()) != frozen["all_currency_weak_components"]
        or sum(int(hits) * n for hits, n in counts.items()) != sum(positives)
        or report["positive_components"] != sum(counts.values()) - counts.get("0", 0)
        or report["minimum_positive_rows_per_partition"] != 2
        or report["required_partitions"] != 3
        or report["positive_support_upper_bound"] != supported
        or report["all_whole_component_splits_ruled_out"] != (supported < 3)
    ):
        raise ValueError("Inconsistent AMLworld component support")
    return (
        f"| [{variant}](reports/metrics-amlworld-{variant}-entity.json) | {positives[0]} | {positives[1]} | "
        f"{positives[2]} | {balance['test']['n']} | {report['positive_components']} | {supported} | Not estimable |"
    )


def build(reports):
    inputs = {}

    def read(name):
        report = json.loads((reports / name).read_bytes())
        inputs[name] = hashlib.sha256(canonical(report)).hexdigest()
        return report

    rows = []
    for split in ("temporal", "entity"):
        report = read(f"metrics-sim-{split}.json")
        model_name = report["metadata"]["operating_model"]
        model = report["models"][model_name]
        rows.append(
            {
                "dataset": "Local simulator",
                "split": split,
                "model": model_name,
                "threshold": model["threshold"],
                "test_rows": model["n"],
                "operating_point": report["metadata"]["operating_point"],
                "roc_auc": estimate(model, "roc_auc"),
                "pr_auc": estimate(model, "pr_auc"),
                "recall_at_fpr_0_001": estimate(model, "recall_at_fpr_0_001"),
                "precision_top_k": estimate(model, "precision_top_k"),
                "alerts_per_day": estimate(model, "alerts_per_day"),
                "ece": estimate(model, "ece"),
            }
        )
    paysim = read("metrics-paysim-temporal.json")["models"]["pre_transfer"]
    rows.append(
        {
            "dataset": "PaySim (pre-transfer)",
            "split": "temporal",
            "model": "XGBoost",
            "threshold": paysim["threshold"],
            "test_rows": paysim["n"],
            "operating_point": "VAL only; empirical FPR bound in training protocol",
            "roc_auc": estimate(paysim, "roc_auc"),
            "pr_auc": estimate(paysim, "pr_auc"),
            "recall_at_fpr_0_001": estimate(paysim, "recall_at_fpr_0_001"),
            "precision_top_k": estimate(paysim, "precision_top_k"),
            "alerts_per_day": estimate(paysim, "alerts_per_day"),
            "ece": estimate(paysim, "ece"),
        }
    )
    amlworld_names = [f"metrics-amlworld-{variant}-temporal.json" for variant in ("HI-Small", "LI-Small")]
    amlworld_present = [(reports / name).exists() for name in amlworld_names]
    if any(amlworld_present) and not all(amlworld_present):
        raise ValueError("README requires both full-network AMLworld variant reports or neither")
    for name, variant in zip(amlworld_names, ("HI-Small", "LI-Small"), strict=True):
        if not (reports / name).exists():
            continue
        report = read(name)
        model = report["models"]["xgb_flow"]
        rows.append(
            {
                "dataset": f"AMLworld {variant} (USD)",
                "split": "fixed temporal",
                "model": "XGBoost flow baseline",
                "threshold": report["metadata"]["threshold"],
                "test_rows": model["n"],
                "operating_point": report["metadata"]["threshold_selection"],
                "roc_auc": estimate(model, "roc_auc"),
                "pr_auc": estimate(model, "pr_auc"),
                "recall_at_fpr_0_001": estimate(model, "recall_at_fpr_0_001"),
                "precision_top_k": estimate(model, "precision_top_k"),
                "alerts_per_day": estimate(model, "alerts_per_day"),
                "ece": estimate(model, "ece"),
            }
        )
    amlworld_gnn_names = [f"metrics-amlworld-{variant}-gnn-temporal.json" for variant in ("HI-Small", "LI-Small")]
    amlworld_gnn_present = [(reports / name).exists() for name in amlworld_gnn_names]
    if any(amlworld_gnn_present) and not all(amlworld_gnn_present):
        raise ValueError("README requires both full-network AMLworld GNN reports or neither")
    for name, variant in zip(amlworld_gnn_names, ("HI-Small", "LI-Small"), strict=True):
        if not (reports / name).exists():
            continue
        report = read(name)
        baseline = read(f"metrics-amlworld-{variant}-temporal.json")
        model = report["models"]["gnn"]
        if (
            report["metadata"]["source_sha256"] != baseline["metadata"]["source_sha256"]
            or model["n"] != baseline["models"]["xgb_flow"]["n"]
            or model["positives"] != baseline["models"]["xgb_flow"]["positives"]
        ):
            raise ValueError(f"AMLworld {variant} GNN report differs from the baseline evaluation population")
        rows.append(
            {
                "dataset": f"AMLworld {variant} (USD)",
                "split": "fixed temporal",
                "model": "Edge-aware GATv2 GNN",
                "threshold": report["metadata"]["threshold"],
                "test_rows": model["n"],
                "operating_point": report["metadata"]["threshold_selection"],
                "roc_auc": estimate(model, "roc_auc"),
                "pr_auc": estimate(model, "pr_auc"),
                "recall_at_fpr_0_001": estimate(model, "recall_at_fpr_0_001"),
                "precision_top_k": estimate(model, "precision_top_k"),
                "alerts_per_day": estimate(model, "alerts_per_day"),
                "ece": estimate(model, "ece"),
            }
        )
    latency = read("latency.json")
    if latency["mode"] != "model":
        raise ValueError("README latency block currently supports explicitly model-only measurements")
    gnn_latency = read("latency-gnn.json") if (reports / "latency-gnn.json").exists() else None
    if gnn_latency and gnn_latency.get("status") != "measured":
        raise ValueError("GNN latency report is present but not measured")
    table = [
        "All datasets below are simulated. Values include 95% confidence intervals.",
        "",
        "| Dataset | Split | Model | Test rows | VAL threshold | ROC-AUC | PR-AUC | Recall @ FPR<=0.1% | Precision @ top-50 | Alerts/day | ECE |",
        "|---|---|---|---:|---:|---|---|---|---|---|---|",
    ]
    for row in rows:
        table.append(
            f"| {row['dataset']} | {row['split']} | {row['model']} | {row['test_rows']} | {number(row['threshold'])} | {cell(row['roc_auc'])} | {cell(row['pr_auc'])} | {cell(row['recall_at_fpr_0_001'])} | {cell(row['precision_top_k'])} | {cell(row['alerts_per_day'])} | {cell(row['ece'])} |"
        )
    table.extend(
        [
            "",
            f"Simulator operating point: {rows[0]['operating_point']}.",
            "The displayed threshold is rounded; serving uses the full-precision artifact value.",
        ]
    )
    if all(amlworld_present):
        table.extend(
            [
                "",
                "AMLworld entity split: positive account/as-of rows on the fixed whole-component assignment (USD labels).",
                "",
                "| Network | Train positives | VAL positives | Test positives | Test rows | Positive components | Supported partitions (upper bound) | Performance |",
                "|---|---:|---:|---:|---:|---:|---:|---|",
            ]
        )
        for variant in ("HI-Small", "LI-Small"):
            entity = read(f"metrics-amlworld-{variant}-entity.json")
            frozen = read(f"amlworld-full-network-{variant}.json")
            table.append(entity_row(entity, frozen, variant))
        table.extend(
            [
                "",
                "The bound counts components with multiple positive rows plus pairs of single-positive components. "
                "It ignores negative-class and partition-size requirements. No seed or threshold was retuned.",
            ]
        )
    speed = [
        "Model-only, single-request wall-clock timings in milliseconds.",
        "",
        "| Load | Requests | Concurrency | p50 | p95 | p99 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for load in ("steady", "burst"):
        record = latency[load]
        speed.append(
            f"| {load} | {record['requests']} | {record['concurrency']} | {number(record['p50_ms'])} | {number(record['p95_ms'])} | {number(record['p99_ms'])} |"
        )
    if gnn_latency:
        speed.extend(
            [
                "",
                "GNN online worker; one request scores the target in its 3-hop ego graph. Successful request timings include process IPC and deadline checks; rejected attempts are reported separately.",
                "",
                "| Load | Requests | Concurrency | Successful | Rejected | Reject rate | Successful p50 | p95 | p99 |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for load in ("steady", "burst"):
            record = gnn_latency[load]
            values = record["successful_latency_ms"]
            speed.append(
                f"| GNN worker {load} | {record['requests']} | {record['concurrency']} | {record['successful_requests']} | {record['rejected_requests']} | {number(record['rejection_rate'] * 100)}% | {number(values['p50_ms']) if values else 'not estimable'} | {number(values['p95_ms']) if values else 'not estimable'} | {number(values['p99_ms']) if values else 'not estimable'} |"
            )
        speed.extend(
            [
                "Synthetic local fixture only; a single-host worker-capacity probe, not a production SLO or capacity guarantee.",
                "See [GNN worker benchmark](reports/latency-gnn.json) for model/data hashes, individual outcomes and exclusions. This is not the Kafka-to-SSE GNN path.",
            ]
        )
    pipeline = read("latency-pipeline.json") if (reports / "latency-pipeline.json").exists() else None
    neural = read("latency-pipeline-gnn.json") if (reports / "latency-pipeline-gnn.json").exists() else None
    if neural is not None and (
        neural.get("status") != "measured"
        or neural.get("model") != "gnn"
        or neural.get("selection") != "isolated_test_override"
        or neural.get("data_provenance") != "synthetic"
    ):
        raise ValueError("Expected an isolated, measured simulator GNN pipeline")
    architecture = [
        "| Boundary | Steady p50 / p95 / p99 (ms) | Burst p50 / p95 / p99 (ms) | Target budget |",
        "|---|---|---|---|",
    ]
    model_cells = [" / ".join(number(latency[load][f"p{p}_ms"]) for p in (50, 95, 99)) for load in ("steady", "burst")]
    architecture.append(f"| Graph-tabular model-only | {model_cells[0]} | {model_cells[1]} | Not set |")

    def network_rows(report, prefix, *, scheduled=False):
        for surface, boundary in (("http", "ML HTTP"), ("kafka_to_sse", "Kafka producer-to-SSE")):
            if scheduled and surface == "kafka_to_sse":
                boundary = "Scheduled transaction to SSE"
            label = prefix + boundary
            cells = []
            for load, concurrency in (("steady", 1), ("burst", 8)):
                record = report[surface][load]
                offered = record.get("offered_per_second") if scheduled else record["concurrency"]
                if (
                    record["degraded_decisions"] != 0
                    or record["requests"] < 100
                    or len(record["durations_ms"]) != record["requests"]
                    or (not scheduled and offered != concurrency)
                    or (scheduled and (not isinstance(offered, int) or offered <= 0))
                    or (scheduled and len(record["samples"]) != record["requests"])
                    or (surface == "kafka_to_sse" and record["decisions_per_transaction"] != 2)
                ):
                    raise ValueError("Incomplete network measurements")
                values = [
                    cell(dict(record["quantiles"][f"p{p}_ms"], interval_method="bootstrap")) for p in (50, 95, 99)
                ]
                speed.append(f"| {label} | {load} | {record['requests']} | {offered} | {' | '.join(values)} |")
                cells.append((f"{offered}/s: " if scheduled else "") + " / ".join(values))
            architecture.append(f"| {label} | {cells[0]} | {cells[1]} | Not set |")

    if pipeline and pipeline.get("status") == "measured":
        if pipeline.get("model") != "tabular_graph":
            raise ValueError("Expected the default graph-tabular network report")
        speed.extend(
            [
                "",
                "Actual-network local stack; individual request timings with 95% bootstrap intervals (ms).",
                "",
                "| Boundary | Load | Requests | Concurrency | p50 | p95 | p99 |",
                "|---|---|---:|---:|---|---|---|",
            ]
        )
        network_rows(pipeline, "Graph-tabular ")
        if neural:
            network_rows(neural, "GNN probe ")
        speed.extend(
            [
                "",
                "Synthetic hot-account traffic on a local stack, not a production SLO. Graph-tabular is the selected simulator path.",
                "Kafka timing starts before producer send and ends after receipt of both committed decisions over HTTP SSE; ingestion REST/outbox is excluded.",
                "See [raw network benchmark](reports/latency-pipeline.json) for identities, sample timings, precise boundaries and limitations.",
            ]
        )
        if neural:
            speed.append(
                "The [GNN network probe](reports/latency-pipeline-gnn.json) explicitly selects the neural path in an isolated test container. Separate runs are not a controlled latency comparison or a model promotion."
            )
    else:
        speed.extend(
            ["", "End-to-end: **not measured successfully**. See [model-only evidence](reports/latency.json)."]
        )
    scheduled_reports = []
    for filename, model, selection, label in (
        ("latency-pipeline-open.json", "tabular_graph", "bundle_default", "Graph-tabular"),
        ("latency-pipeline-gnn-open.json", "gnn", "isolated_test_override", "GNN probe"),
    ):
        if not (reports / filename).exists():
            continue
        report = read(filename)
        if (
            report.get("status") != "measured"
            or report.get("arrivals") != "open"
            or report.get("model") != model
            or report.get("selection") != selection
            or report.get("data_provenance") != "synthetic"
        ):
            raise ValueError(f"Invalid scheduled network evidence: {filename}")
        if not scheduled_reports:
            speed.extend(
                [
                    "",
                    "**Open-loop local measurements** (ms, 95% request-bootstrap intervals).",
                    "Each timer starts at its planned arrival, including late client dispatch. Kafka timing also includes transaction preparation.",
                    "These short synthetic waves do not establish sustainable throughput or production capacity.",
                    "",
                    "| Boundary | Load | Requests | Offered/s | p50 | p95 | p99 |",
                    "|---|---|---:|---:|---|---|---|",
                ]
            )
        network_rows(report, f"Open-loop {label} ", scheduled=True)
        scheduled_reports.append(f"[{label}](reports/{filename})")
    if scheduled_reports:
        speed.extend(["", "Arrival ledgers: " + ", ".join(scheduled_reports) + "."])
        speed.append(
            "The earlier [GNN run](reports/runs/phase3-open-loop/gnn-concurrency-rejection.json) hit the server concurrency limit. "
            "The successful GNN probe uses a rebuilt image without duplicate ensemble scoring. "
            "The two model runs are not a controlled comparison."
        )
    for stage in (
        "Kafka queue alone",
        "Feature fetch alone",
        *(("GNN path",) if not neural else ()),
        "Policy/persistence alone",
        "SSE delivery alone",
    ):
        architecture.append(f"| {stage} | Not measured | Not measured | Not set |")
    if gnn_latency:
        gnn_cells = [
            " / ".join(number(gnn_latency[load]["successful_latency_ms"][f"p{p}_ms"]) for p in (50, 95, 99))
            if gnn_latency[load]["successful_latency_ms"]
            else "not estimable"
            for load in ("steady", "burst")
        ]
        architecture.append(
            f"| GNN worker request (3-hop ego inference only) | {gnn_cells[0]} | {gnn_cells[1]} | Not set |"
        )
    return {
        "data_provenance": "synthetic",
        "rows": rows,
        "latency": latency,
        "pipeline": pipeline,
        "gnn_pipeline": neural,
        "source_canonical_json_sha256": inputs,
    }, {
        "METRICS": "\n".join(table),
        "LATENCY": "\n".join(speed),
        "ARCH_LATENCY": "\n".join(architecture),
    }


def replace_block(document, name, content):
    start, end = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    if document.count(start) != 1 or document.count(end) != 1:
        raise ValueError(f"Require exactly one {name} marker pair")
    prefix, tail = document.split(start)
    _, suffix = tail.split(end)
    return f"{prefix}{start}\n{content}\n{end}{suffix}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    receipt, blocks = build(ROOT / "reports")
    path, receipt_path = ROOT / "README.md", ROOT / "reports/readme-metrics.json"
    original = path.read_text(encoding="utf-8")
    rendered = original
    for name in ("METRICS", "LATENCY"):
        rendered = replace_block(rendered, name, blocks[name])
    architecture_path = ROOT / "docs/ARCHITECTURE.md"
    architecture = architecture_path.read_text(encoding="utf-8")
    updated_architecture = replace_block(architecture, "ARCH_LATENCY", blocks["ARCH_LATENCY"])
    if args.check:
        if (
            original != rendered
            or architecture != updated_architecture
            or not receipt_path.exists()
            or json.loads(receipt_path.read_bytes()) != receipt
        ):
            raise SystemExit("Generated README evidence is stale or was edited; rerun the renderer")
    else:
        path.write_text(rendered, encoding="utf-8", newline="\n")
        architecture_path.write_text(updated_architecture, encoding="utf-8", newline="\n")
        receipt_path.write_bytes(canonical(receipt))
    print(
        "PASS: README tables match measured JSON reports"
        if args.check
        else "Rendered README tables and reports/readme-metrics.json"
    )


if __name__ == "__main__":
    main()
