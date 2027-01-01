import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const root = new URL('../../', import.meta.url);
const sources = {};
async function report(name) {
  const bytes = await readFile(new URL(`reports/${name}.json`, root));
  sources[`reports/${name}.json`] = createHash('sha256').update(bytes).digest('hex');
  return JSON.parse(bytes);
}
const paysim = await report('metrics-paysim-temporal');
const temporal = await report('metrics-sim-temporal');
const entity = await report('metrics-sim-entity');
function metrics(model) {
  const selected = {};
  for (const name of ['pr_auc', 'recall', 'fpr']) {
    const value = model.metrics[name];
    const interval = value?.ci95;
    if (!Number.isFinite(value?.value) || !Array.isArray(interval) || interval.length !== 2 ||
        !interval.every(Number.isFinite) || !(0 <= interval[0] && interval[0] <= value.value && value.value <= interval[1] && interval[1] <= 1)) {
      throw new Error(`Missing measured ${name}; refusing to publish substitute figures`);
    }
    const exact = model.exact_binomial_ci95?.[name];
    if (interval[0] === interval[1] && exact) {
      if (exact.length !== 2 || !exact.every(Number.isFinite) || exact[0] > value.value || exact[1] < value.value || exact[0] < 0 || exact[1] > 1) {
        throw new Error(`Invalid exact interval for ${name}`);
      }
      selected[name] = { value: value.value, ci95: exact, interval_method: 'exact binomial' };
    } else {
      selected[name] = { value: value.value, ci95: interval, interval_method: 'row bootstrap' };
    }
  }
  return selected;
}
function simulator(input, split) {
  const candidate = input.models.tabular_graph;
  return { dataset: 'Local account simulator', split, model: 'XGBoost + graph features', ...metrics(candidate) };
}
async function amlworld(variant) {
  const flow = await report(`metrics-amlworld-${variant}-temporal`);
  const neural = await report(`metrics-amlworld-${variant}-gnn-temporal`);
  const support = await report(`metrics-amlworld-${variant}-entity`);
  const baseline = flow.models.xgb_flow;
  const gnn = neural.models.gnn;
  if (!/^[a-f0-9]{64}$/.test(support.source_sha256) || support.variant !== variant ||
      support.currency !== 'USD' || support.data_provenance !== 'synthetic' ||
      support.split !== 'entity' || support.status !== 'not_estimable' ||
      support.performance !== null || support.class_balance.test.positives !== 0 ||
      !Number.isSafeInteger(baseline.n) || !Number.isSafeInteger(baseline.positives) ||
      baseline.positives < 1 || baseline.positives >= baseline.n ||
      baseline.n !== gnn.n || baseline.positives !== gnn.positives) {
    throw new Error(`Inconsistent AMLworld cohorts or changed entity support: ${variant}`);
  }
  function candidate({ metadata }, model) {
    if (metadata.variant !== variant || metadata.source_sha256 !== support.source_sha256 ||
        metadata.data_provenance !== 'synthetic' || metadata.currency !== 'USD' ||
        !metadata.split.startsWith('fixed purged temporal') || !metadata.threshold_selection.startsWith('VAL only') ||
        !Number.isFinite(metadata.threshold)) throw new Error(`Unexpected AMLworld protocol: ${variant}`);
    return { threshold: metadata.threshold, policy: metadata.threshold_selection, ...metrics(model) };
  }
  return {
    variant, currency: support.currency, split: 'fixed purged temporal',
    test_rows: baseline.n, positives: baseline.positives,
    xgb_flow: candidate(flow, baseline), gnn: candidate(neural, gnn),
    entity: { status: support.status, performance: support.performance, test: support.class_balance.test },
  };
}
const evidence = {
  data_provenance: 'synthetic',
  source_sha256: sources,
  paysim: {
    dataset: 'PaySim', split: 'temporal', model: 'XGBoost, pre-transfer inputs',
    task: paysim.metadata.task, test_rows: paysim.metadata.counts.test,
    threshold: paysim.models.pre_transfer.threshold,
    ...metrics(paysim.models.pre_transfer),
    limitations: paysim.metadata.limitations,
  },
  simulator: [simulator(temporal, 'temporal'), simulator(entity, 'entity-disjoint')],
  amlworld: [await amlworld('HI-Small'), await amlworld('LI-Small')],
  notes: [
    'Simulated transaction classification is not validation of future account or ring detection.',
    'Thresholds were selected on validation data, not the test set.',
    'Intervals are row-bootstrap 95% confidence intervals unless marked exact binomial. Account and temporal dependence are not modeled.',
    'AMLworld measures future account labels on full-network USD temporal snapshots. Neither fixed entity test cohort has positive labels. Entity recall cannot be estimated.',
    'The GNN probe is a research comparison, not a deployment decision.',
    'No real financial recovery, customer deployment or direct I4C/NCRP access is claimed.',
  ],
};
const output = `${JSON.stringify(evidence, null, 2)}\n`;
for (const relative of ['reports/site-evidence.json', 'frontend/website/public/evidence.json']) {
  const url = new URL(relative, root);
  if (process.argv.includes('--check')) {
    if (await readFile(url, 'utf8') !== output) throw new Error(`Stale generated evidence: ${relative}`);
  } else {
    await mkdir(new URL('./', url), { recursive: true });
    await writeFile(url, output);
  }
}
console.log(`PASS: ${process.argv.includes('--check') ? 'checked' : 'generated'} public evidence from ${Object.keys(sources).length} measured reports (${fileURLToPath(root)})`);
