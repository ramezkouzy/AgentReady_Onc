"""Check snapshot integrity, identifiers, missingness and score bounds offline."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'manifest.json').read_text())
for name, entry in manifest['files'].items():
    p = ROOT / name
    assert p.is_file() and not p.is_symlink(), name
    assert p.stat().st_size == entry['bytes'], name
    assert hashlib.sha256(p.read_bytes()).hexdigest() == entry['sha256'], name


def read(name):
    with (ROOT / name).open(newline='') as f:
        return list(csv.DictReader(f))


urls = read('results/2026-11-28/composite_url_scores.csv')
programs = read('results/2026-11-28/composite_program_scores.csv')
gaps = read('results/gap_audit_2026-11-28/missing_components_by_url.csv')
assert len(urls) == len(gaps) == 1204
assert len(programs) == 1374
ids = {r['page_id'] for r in urls}
assert len(ids) == 1204 and ids == {r['page_id'] for r in gaps}
assert len({r['hospital_id'] for r in programs}) == 1374
assert all(not r['page_id'] or r['page_id'] in ids for r in programs)
strict = [r for r in urls if r['strict_composite']]
qualified = [r for r in urls if r['coverage_qualified_composite']]
assert len(strict) == 332 and len(qualified) == 436
assert sum(int(r['missing_component_count']) == 0 for r in gaps) == len(strict)
for r in urls:
    lo, hi = float(r['lower_bound']), float(r['upper_bound'])
    assert math.isfinite(lo) and math.isfinite(hi)
    assert lo >= -1e-9 and lo <= hi + 1e-9 and hi <= 100 + 1e-9
    if r['strict_composite']:
        assert math.isclose(float(r['strict_composite']), lo, abs_tol=1e-9)
        assert math.isclose(lo, hi, abs_tol=1e-9)
print(json.dumps({'file_hashes_verified': len(manifest['files']),
                  'url_rows': len(urls), 'program_rows': len(programs),
                  'strict_scores': len(strict), 'qualified_scores': len(qualified),
                  'joins_and_bounds_verified': True}, indent=2))

# Supplemental checks are independent of raw archive availability.
recovery = read('results/2026-11-28-recovered/composite_url_scores.csv')
provenance = read('data/recovery/component_provenance.csv')
residual = read('data/recovery/unresolved_components.csv')
assert len(recovery) == 1204 and len(provenance) == 18060 and len(residual) == 4504
assert len({(r['page_id'], r['component']) for r in provenance}) == 18060
assert len({r['page_id'] for r in recovery if r['strict_composite']}) == 636
assert sum(bool(r['coverage_qualified_composite']) for r in recovery) == 693
assert all(r['reason'] and r['state'] for r in residual)
assert {(r['page_id'], r['component']) for r in residual} == {(r['page_id'], r['component']) for r in provenance if not r['value']}
original = {r['page_id']: r for r in urls}
for r in recovery:
    if original[r['page_id']]['strict_composite']:
        assert math.isclose(float(r['strict_composite']), float(original[r['page_id']]['strict_composite']), abs_tol=1e-10)
    lo, hi = float(r['lower_bound']), float(r['upper_bound'])
    assert 0 <= lo <= hi + 1e-10 <= 100 + 1e-9
    if r['strict_composite']: assert math.isclose(lo, hi, abs_tol=1e-10)
summary = json.loads((ROOT / 'data/recovery/final_summary.json').read_text())
assert summary['collection_complete'] and summary['unfinished_valid_jobs'] == 0
assert summary['lighthouse_scans_repeated'] == summary['cloudflare_scans_repeated'] == 0
import gzip
observations = [json.loads(line) for line in gzip.decompress((ROOT / 'data/recovery/direct_observations.jsonl.gz').read_bytes()).decode().splitlines()]
assert len(observations) == 4896
assert len({r['record']['job_id'] for r in observations}) == len(observations)
assert all('\n' not in ((r['record'].get('response') or {}).get('error') or '') for r in observations)
print(json.dumps({'recovered_strict_scores': 636, 'qualified_scores': 693, 'provenance_cells': len(provenance), 'remaining_unknown_cells': len(residual), 'unique_collection_jobs': len(observations), 'original_complete_scores_unchanged': True, 'vendor_scans_repeated': 0}, indent=2))

comparators = read('data/comparators/2026-11-28/comparator_url_measurements.csv')
comparator_cells = read('data/comparators/2026-11-28/comparator_component_provenance.csv')
assert len(comparators) == 52 and len({r['page_id'] for r in comparators}) == 52
assert len(comparator_cells) == 780 and len({(r['page_id'], r['component']) for r in comparator_cells}) == 780
from collections import Counter
assert Counter(r['panel'] for r in comparators) == {'oncology_reference': 12, 'consumer_finance': 20, 'consumer_travel_retail': 20}
assert Counter(r['panel'] for r in comparators if r['strict_composite']) == {'oncology_reference': 8, 'consumer_finance': 10, 'consumer_travel_retail': 5}
obs = [json.loads(line) for line in gzip.decompress((ROOT / 'data/comparators/2026-11-28/direct_observations.jsonl.gz').read_bytes()).decode().splitlines()]
assert len(obs) == 877
resource_ids = [r['record']['job_id'] for r in obs if 'job_id' in r['record']]
assert len(resource_ids) == len(set(resource_ids)) == 825
summary = json.loads((ROOT / 'data/comparators/2026-11-28/measurement_summary.json').read_text())
assert summary['collection_complete'] and summary['planned_resource_jobs'] == summary['completed_resource_records'] == 825
print(json.dumps({'comparator_portals': 52, 'completed_resource_jobs': 825, 'comparator_component_cells': 780, 'strict_comparator_scores': 23, 'no_repeated_resource_job_ids': True}, indent=2))
