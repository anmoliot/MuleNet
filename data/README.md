# Data Sources and Consent

No raw/generated/processed datasets are committed. The new loaders never fall
back to a simulator. Missing files, invalid rows, currencies, labels and timestamps
raise errors. Dataset bytes and supplier metadata are hashed in download receipts
under reports/. The initial checkout lacked data; public versioned supplier
endpoints were later verified and the requested files downloaded without account
credentials. Generated receipts record supplier versions, licenses and hashes.
Acquisition alone establishes no predictive performance.

## IBM AMLworld

Primary laundering-typology benchmark: HI-Small and LI-Small transaction CSVs from
[the supplier's Kaggle listing](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml).
[IBM's source description](https://github.com/IBM/AML-Data/blob/main/README.md)
identifies the data as simulated and distinguishes its CDLA-Sharing-1.0 data
license from the repository's Apache code license. Review the actual supplier
terms before use or redistribution; this is a provenance note, not legal advice.

Generated [HI-Small](../reports/profile-HI-Small.json) and
[LI-Small](../reports/profile-LI-Small.json) raw-file inventories record source
hashes and dataset composition. `scripts/profile_datasets.py` regenerates them.
The full-network USD temporal flow baseline is trained and evaluated without
edge sampling by:

```text
python scripts/reproduce.py train --dataset amlworld --run-id amlworld-full-v1
python scripts/reproduce.py eval --dataset amlworld --run-id amlworld-full-v1
```

This evaluates every USD edge/account at the audited daily as-of points using a
first-order XGBoost flow model, not a GNN or a claim of full topological
coverage. Metrics, source hashes, uncertainty intervals and explicit limitations
are written to `reports/metrics-amlworld-{HI-Small,LI-Small}-temporal.json`;
the entity-disjoint result stays not estimable when its fixed split lacks enough
independent positives. The input remains simulated AMLworld data, not production
ground truth.

```text
python scripts/download_data.py --dataset amlworld --variant HI-Small --license-acknowledged CDLA-Sharing-1.0 --public
python scripts/download_data.py --dataset amlworld --variant LI-Small --license-acknowledged CDLA-Sharing-1.0 --public
```

The public mode verifies supplier visibility/license metadata and pins its version
in the download URL. It enforces response/decompression size limits and stages
incomplete files. The optional authenticated CLI mode requires local credentials.
No tokens go in commands, reports, chat or the repository. Neither mode overwrites
an existing CSV or substitutes synthetic fixtures on error.
CLI syntax follows [Kaggle's documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/datasets.md).

Loader semantics: preserve every transaction with its timestamp and row ID;
namespace account IDs by bank; duplicate Account headers are read positionally.
Use Payment Currency as the amount numeraire. Extract features per currency, never
sum USD/EUR/INR. Receiver figures represent paid-denomination flow, not a verified
FX conversion or settled received balance. Aggregate laundering flags support
future-window account labels; optional pattern files are not inferred from fraud
flags and external per-typology evaluation needs supplier pattern annotations.

## Full-Network Split Feasibility

```text
python scripts/audit_amlworld_network.py --variant HI-Small
python scripts/audit_amlworld_network.py --variant LI-Small
```

These streaming audits validate every CSV row through the shared ingestion code,
verify supplier hashes before and after execution, retain every network edge for
component assignment, and compare their split counts against the reference
split implementation in tests. Currency-scoped future labels do not sum or
convert currencies. All-period components are used only for entity isolation,
never as model features.

The [HI-Small report](../reports/amlworld-full-network-HI-Small.json) and
[LI-Small report](../reports/amlworld-full-network-LI-Small.json) record the full
network topology, deterministic assignment and future-label class balance.
Their fixed entity splits are not estimable; changing assignment after observing
held-out labels would be a different, label-conditioned protocol. Temporal class
balance is feasible, but scalable full-network features and models remain
unimplemented. Every performance field is deliberately null. These reports
replace no primary benchmark and are not a model evaluation or topology AUC.

## PaySim

Secondary transaction benchmark only, from
[the author's linked dataset](https://www.kaggle.com/datasets/ealaxi/paysim1).
The [simulator author](https://github.com/EdgarLopezPhD/PaySim) describes simulated
mobile-money data. Do not call it real bank ground truth. The simulator's GPL
license is not automatically the dataset license. Kaggle's public supplier API
identifies the data license as CC BY-SA 4.0; the actual response is retained
locally and hashed in the download receipt. Review the supplier terms before use:

```text
python scripts/download_data.py --dataset paysim --variant default --license-acknowledged CC-BY-SA-4.0 --public
```

This provenance record is not a legal opinion. Currency is XXX (unspecified simulated units), not INR. Steps
are treated as event-hour offsets. Balance-delta errors on already observed past
events are available with missingness indicators; never use future transaction
balances to predict their own labels. A later transaction-level diagnostic must
separately disclose any contemporaneous/post-transfer balances. Originator
repetition is measured from the supplied file by `scripts/profile_datasets.py`;
see the generated [PaySim inventory](../reports/profile-paysim.json) for counts,
ratio and source hash. This is a dataset diagnostic, not a model metric. PaySim
alone cannot validate generalization to multi-hop laundering topology.

The [user-supplied notebook](https://www.kaggle.com/code/kartik2112/fraud-detection-on-paysim-dataset)
was inspected, not executed. It uses a random transaction split and balance-error
features containing post-transfer balances. Its reported result is not imported
into MuleNet. Pre-transfer evaluation and retrospective balance diagnostics must
remain separately labelled protocols, with thresholds fitted on validation only.

## Own Simulator

```text
cd ml_service
python -m simulation.generator --allow-synthetic --out ../data/generated/demo.json
```

Synthetic consent is mandatory, JSON is stamped data_provenance:
synthetic, and no automatic fallback is supported. Configuration controls graph
components, days, typologies, layering depth, relay delay, splitting, merchant hop,
timing/amount noise and fraud probability. Benign cycles, pass-through merchants,
salary/rent/EMI and noise overlap suspicious patterns. IDs do not encode labels.
Typology/account tags are annotations, never feature inputs. This is a structural
stress fixture, not a validated ledger simulator or evidence of economic benefit.

New core events use UTC epoch seconds. Window bounds are left-open/right-closed;
feature edges satisfy ts <= as_of; labels use (as_of, as_of + horizon] with an
explicit completeness watermark. Event arrival is assumed immediately observable:
backdated investigator labels require a separate known-at-time history before
production use. Duplicate IDs are idempotent; conflicting payloads are rejected.
