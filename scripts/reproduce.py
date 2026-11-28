"""Reproduce the statistical analysis from frozen exported measurements, offline."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, default=ROOT / 'reproduced_results')
args = parser.parse_args()
out = args.out.resolve()
if out.exists():
    parser.error(f'Output already exists; choose a new folder: {out}')
out.mkdir(parents=True)
env = dict(os.environ, ARO_INPUT_BUNDLE=str(ROOT / 'data/inputs'),
           ARO_ANALYSIS_OUT=str(out), ARO_VERIFY_ARCHIVES='0',
           MPLCONFIGDIR=str(out / '.mplconfig'), XDG_CACHE_HOME=str(out / '.cache'))


def run(name):
    print(f'Running {name}', flush=True)
    subprocess.run([sys.executable, str(ROOT / 'analysis' / name)],
                   cwd=ROOT, env=env, check=True)


run('rerun_listed_urls.py')
run('verify_listed_url_analysis.py')
for p in (ROOT / 'data/inputs/composite').iterdir():
    if p.is_file():
        shutil.copyfile(p, out / p.name)
run('analyze_composite.py')
run('verify_composite_analysis.py')
run('present_listed_url_analysis.py')
run('present_composite.py')

# Compare substantive tables with the frozen snapshot. Paths/timestamps/figure
# metadata are allowed to change; numerical results and row ordering are not.
import numpy as np
import pandas as pd

tables = ['score_summary.csv', 'correlations.csv', 'clustered_models.csv',
          'composite_summary.csv', 'composite_models.csv',
          'composite_correlations.csv', 'composite_component_coverage.csv']
for name in tables:
    actual = pd.read_csv(out / name)
    expected = pd.read_csv(ROOT / 'results/2026-11-28' / name)
    assert actual.shape == expected.shape and actual.columns.equals(expected.columns), name
    for col in expected:
        a, b = actual[col], expected[col]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            assert np.allclose(a, b, equal_nan=True, rtol=1e-10, atol=1e-10), (name, col)
        else:
            assert a.fillna('').equals(b.fillna('')), (name, col)
summary = {'tables_compared': tables, 'numerical_tolerance': 1e-10,
           'matches_frozen_results': True, 'website_requests': 0}
(out / 'github_reproduction_check.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
print(f'Report: {out / "analysis_report.html"}')
