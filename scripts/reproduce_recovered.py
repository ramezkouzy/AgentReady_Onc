"""Reproduce the completed recovery analysis offline and compare frozen results."""
import argparse,json,os,subprocess,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'reproduced_recovery_results');a=p.parse_args();out=a.out.resolve()
if out.exists():p.error(f'Output exists; choose a new directory: {out}')
env=dict(os.environ,ARO_VERIFY_ARCHIVES='0')
subprocess.run([sys.executable,str(ROOT/'analysis/run_recovered_analysis.py'),'--out',str(out),'--inputs',str(ROOT/'data/inputs'),'--baseline',str(ROOT/'results/2026-11-28'),'--recovery',str(ROOT/'data/recovery')],cwd=ROOT,env=env,check=True)
tables=['score_summary.csv','correlations.csv','clustered_models.csv','composite_summary.csv','composite_models.csv','composite_correlations.csv','composite_component_coverage.csv','composite_url_scores.csv','composite_program_scores.csv','composite_functional_accessibility.csv','composite_archetypes.csv','composite_sensitivities.csv','recovery_score_sensitivities.csv','recovery_completeness_by_tier.csv','recovery_sensitivity_models.csv','recovery_paired_complete_scores.csv','recovery_measurement_sensitivities.csv','recovery_measurement_sensitivity_scores.csv']
for name in tables:
 actual=pd.read_csv(out/name);expected=pd.read_csv(ROOT/'results/2026-11-28-recovered'/name)
 assert actual.shape==expected.shape and actual.columns.equals(expected.columns),name
 for col in expected:
  x,y=actual[col],expected[col]
  if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):assert np.allclose(x,y,equal_nan=True,rtol=1e-10,atol=1e-10),(name,col)
  else:assert x.fillna('').equals(y.fillna('')),(name,col)
result={'tables_compared':tables,'matches_frozen_results':True,'numerical_tolerance':1e-10,'website_requests':0,'raw_archive_extraction_repeated':False}
(out/'recovery_reproduction_check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
