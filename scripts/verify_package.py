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
