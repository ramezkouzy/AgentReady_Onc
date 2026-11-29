"""Reproduce comparator tables offline from exported measured inputs."""
import json,math,os
from pathlib import Path
import numpy as np
import pandas as pd
from statsmodels.stats.proportion import proportion_confint
ROOT=Path(__file__).resolve().parents[1]
BUNDLE=Path(os.environ.get('ARO_COMPARATOR_BUNDLE',ROOT/'outputs/comparator_panels_2026_11_28')).resolve()
OUT=Path(os.environ.get('ARO_COMPARATOR_OUT',BUNDLE)).resolve();OUT.mkdir(parents=True,exist_ok=True)
core=pd.read_csv(BUNDLE/'core_client_comparison.csv');combined=pd.read_csv(BUNDLE/'component_comparison_inputs.csv')
# Wilson interval is descriptive conditional on the purpose-selected sites.
def binary(g,key,label,scope):
 values=g[key].dropna().astype(float);n=len(values);positive=int(values.eq(1).sum());assert values.isin([0,1]).all()
 lo,hi=proportion_confint(positive,n,alpha=.05,method='wilson') if n else (np.nan,np.nan)
 if n:
  z=1.959963984540054;p=positive/n;den=1+z*z/n;mid=(p+z*z/(2*n))/den;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
  assert np.allclose([lo,hi],[mid-half,mid+half],atol=1e-12)
 return dict(panel=g.panel.iloc[0],scope=scope,metric=key,label=label,frame_urls=len(g),positive=positive,determinate=n,unknown=len(g)-n,rate=positive/n if n else None,ci_low=lo,ci_high=hi,all_target_lower=positive/len(g),all_target_upper=(positive+len(g)-n)/len(g))
core_metrics={k:k.replace('_',' ') for k in ['http_restriction','browser_restriction','http_measured_html','browser_measured_html','http_transport_failure','browser_transport_failure']}
primary=[]
for panel,g in core.groupby('panel',sort=False):
 for key,label in core_metrics.items():primary.append(binary(g,key,label,'all_requested_addresses'))
 if panel=='oncology_programs':
  for name,sub in [('root_requests',g[~g.listed_has_path_or_query]),('path_or_query_requests',g[g.listed_has_path_or_query])]:
   for key,label in core_metrics.items():primary.append(binary(sub,key,label,name))
pd.DataFrame(primary).to_csv(OUT/'core_client_summary.csv',index=False)
features=[]
for panel,g in combined.groupby('panel',sort=False):
 for key in ['robots_present','retrieval_allowed','content_signal','sitemap','link_header','markdown','llms_within_ceiling','healthcare_jsonld','canonical','temporal','protocol','functional_accessibility']:
  features.append(binary(g,key,key,'all_requested_addresses'))
pd.DataFrame(features).to_csv(OUT/'component_comparison_summary.csv',index=False)
score_rows=[]
for panel,g in combined[~combined.panel.eq('oncology_programs_direct_only')].groupby('panel',sort=False):
 for key in ['strict_composite','coverage_qualified_composite','sector_neutral_composite','ssr_ratio','semantic_controls','html_efficiency']:
  x=g[key].dropna();score_rows.append(dict(panel=panel,metric=key,frame_urls=len(g),observed=len(x),unknown=len(g)-len(x),median=x.median(),q1=x.quantile(.25),q3=x.quantile(.75),mean=x.mean()))
pd.DataFrame(score_rows).to_csv(OUT/'comparator_score_summary.csv',index=False)
paired=[]
for panel,g in core.groupby('panel'):
 for h,b in [('restricted','restricted'),('restricted','not_restricted_response'),('not_restricted_response','restricted'),('not_restricted_response','not_restricted_response')]:
  paired.append(dict(panel=panel,http=h,browser=b,urls=int((g.http_restriction_state.eq(h)&g.browser_restriction_state.eq(b)).sum())))
 paired.append(dict(panel=panel,http='either_client_transport_unresolved',browser='either_client_transport_unresolved',urls=int((g.http_restriction_state.eq('transport_unresolved')|g.browser_restriction_state.eq('transport_unresolved')).sum())))
pd.DataFrame(paired).to_csv(OUT/'paired_client_restrictions.csv',index=False)
summary=json.loads((BUNDLE/'measurement_summary.json').read_text());summary['core_client_summary']=primary
(OUT/'analysis_summary.json').write_text(json.dumps(summary,indent=2,default=lambda x:int(x) if isinstance(x,np.integer) else float(x))+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='core_client_summary'},indent=2))
