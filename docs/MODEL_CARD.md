# Model Card: Research Candidates

## Intended Use

Offline fraud-model evaluation and simulated investigator workflow research.
Not for autonomous bank freezes, denial of service to customers or regulatory
filings. Scores are task-specific estimates, not determinations of criminal intent.

## Data and Protocol

AMLworld, PaySim and the local typology generator are simulated. Dataset versions,
licenses and hashes are recorded under reports; raw inputs remain local. Shared
features observe only events at or before query time. Account labels concern a
separate future interval. Temporal splits are purged; entity splits isolate whole
connected components. PaySim is a separate transaction task with pre-transfer
features and an explicitly separate post-transfer diagnostic.

## Models and Evidence

XGBoost uses validation early stopping, isotonic calibration and validation-only
operating thresholds. The GNN uses actual edge-aware message passing and neighbor
sampling. Isolation Forest is an unsupervised continuous signal, not a calibrated
fraud probability. Stacking uses validation out-of-fold predictions. Manifest and
schema checks precede parsing; integrity does not establish publisher identity.

Measured evidence is in [metrics](../reports/metrics.json),
[ablation](../reports/ablation.json), [typology](../reports/typology.json),
[adversarial](../reports/adversarial.json) and
[calibration](../reports/calibration.json). The generated README summarizes it.
Full-network USD temporal AMLworld flow baselines are measured in the
[HI-Small report](../reports/metrics-amlworld-HI-Small-temporal.json) and
[LI-Small report](../reports/metrics-amlworld-LI-Small-temporal.json). They use
first-order account flow features, not the multi-hop/GNN pipeline; their fixed
entity-disjoint split is not estimable and establishes no entity generalization.
The [HI-Small](../reports/metrics-amlworld-HI-Small-entity.json) and
[LI-Small](../reports/metrics-amlworld-LI-Small-entity.json) support reports
count positive account/time rows, not independent laundering events. All
currencies connect accounts for isolation; only eligible future USD labels
contribute positives. A component cannot supply more than one partition.
For HI-Small, even combining the singleton-positive components cannot support
all required partitions. For LI-Small the bound alone is inconclusive, and
the fixed test partition contains no positives. Neither report fits a model.

The full-network edge-aware GATv2 evaluation and aligned comparisons are in the
[HI-Small GNN report](../reports/metrics-amlworld-HI-Small-gnn-temporal.json)
and [LI-Small GNN report](../reports/metrics-amlworld-LI-Small-gnn-temporal.json).
The HI-Small test comparison favors the flow baseline at the selected low-FPR
operating point. LI-Small has a higher GNN point estimate there, but sparse
positives and broad uncertainty make that result fragile. The report's
evaluation-side gate selects the GNN only for LI-Small; it does not change the
serving model. Both sources are simulated, and neither supports entity
generalization, per-typology performance, cash-out lead time, or production
effectiveness. The recorded simulator operating point misses positive cases in
held-out evaluation. Cohort feasibility diagnostics are not model performance.

## Failure Modes and Harm

Simulation mismatch, coarse validation FPR resolution, delayed relay, amount
splitting, merchant camouflage and incomplete histories can undermine detection.
Row-bootstrap intervals ignore account/ring dependence. Reusing validation for
calibration and threshold selection can overfit. SHAP explains model output,
not intent; observed evidence paths are not causal GNN explanations.

A false hold can interrupt essential payments, damage reputations and burden
investigators. Cost parameters are assumptions, not measured losses or recovery.
SOFT_HOLD is an internal bounded review state with release/appeal workflows, not
a bank action. Feedback needs independent review and quality controls; previous
model decisions are not ground truth. No live recovery or bank effectiveness has
been measured. Independent fairness and customer-impact studies remain absent.

## Deployment Limits

Drift baselines are hash-verified samples of TRAIN feature rows and fitted-model
scores, not test rows or the first live requests. Tenant-isolated feature/score
PSI/KS monitors have bounded, expiring windows and explicit readiness. Their
review thresholds are heuristics; neither multiple-testing control nor a live
false-drift-alarm rate is established. A constructed replay/shift probe verifies
behavior, not bank performance. Monitoring never changes scores, thresholds,
labels, holds or registry promotion automatically. Old bundles without baseline
evidence are incompatible with the new serving contract and must be retrained.

The current Phase 2 hosted Security workflow passed its configured checks, but
production approval, external validation, publisher attestation and
operating-organization sign-off are absent. Online GNN serving latency and
deployment-scale capacity have not been measured.
