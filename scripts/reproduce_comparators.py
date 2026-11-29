"""Reproduce the comparator summary tables, figures and HTML offline."""
import argparse,json,os,subprocess,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'reproduced_comparator_results');a=p.parse_args();out=a.out.resolve()
if out.exists():p.error(f'Output directory exists: {out}')
bundle=ROOT/'data/comparators/2026-11-28';expected=ROOT/'results/comparators-2026-11-28';env=dict(os.environ,ARO_COMPARATOR_BUNDLE=str(bundle),ARO_COMPARATOR_OUT=str(out),MPLCONFIGDIR=str(out/'.mplconfig'),XDG_CACHE_HOME=str(out/'.cache'))
for name in ['summarize_comparator_panels.py','verify_comparator_analysis.py','present_comparator_panels.py']:
 subprocess.run([sys.executable,str(ROOT/'analysis'/name)],cwd=ROOT,env=env,check=True)
tables=['core_client_summary.csv','component_comparison_summary.csv','comparator_score_summary.csv','paired_client_restrictions.csv']
for name in tables:
 x=pd.read_csv(out/name);y=pd.read_csv(expected/name);assert x.shape==y.shape and x.columns.equals(y.columns),name
 for k in y:
  if pd.api.types.is_numeric_dtype(x[k]) and pd.api.types.is_numeric_dtype(y[k]):assert np.allclose(x[k],y[k],equal_nan=True,rtol=1e-10,atol=1e-10),(name,k)
  else:assert x[k].fillna('').equals(y[k].fillna('')),(name,k)
result={'tables_compared':tables,'matches_frozen_results':True,'numerical_tolerance':1e-10,'website_requests':0,'raw_measurement_extraction_repeated':False}
(out/'reproduction_check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
