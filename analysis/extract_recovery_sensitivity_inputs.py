"""Extract source-specific sensitivity inputs offline; raw-archive dependent."""
import gzip
import json
from pathlib import Path
import pandas as pd
from recovery_resources import parse_links
from recovery_html import extract_metadata

ROOT=Path(__file__).resolve().parents[1];REC=ROOT/'outputs/composite_recovery_2026_11_28'
d=pd.read_csv(REC/'recovered_measurements.csv');p=pd.read_csv(ROOT/'expanded_audit/runs/pages_full_v2/page_metrics.csv').set_index('page_id')
provenance=pd.read_csv(REC/'component_provenance.csv').set_index(['page_id','component'])
medical={'Hospital','MedicalOrganization','Physician','MedicalClinic','MedicalBusiness'};rows=[]
for _,r in d.iterrows():
    narrow=None;link=None if pd.isna(r.link_header) else float(r.link_header)
    raw_types=p.loc[r.page_id,'page.rendered_schema_org_types'];source=None
    if isinstance(raw_types,str):narrow=float(bool(set(json.loads(raw_types))&medical));source=str(ROOT/'expanded_audit/runs/pages_full_v2/sites'/f'{r.page_id}.json')
    if narrow is None and pd.notna(r.healthcare_jsonld):
        for file in json.loads(provenance.loc[(r.page_id,'healthcare_jsonld'),'source_files_json']):
            path=Path(file);site=json.loads(path.read_text());b=site.get('browser') or {};ref=b.get('rendered_archive')
            if b.get('state')=='measured' and ref:
                body=gzip.decompress((path.parent.parent/ref['path']).read_bytes()).decode('utf-8',errors='replace')
                narrow=float(bool(set(extract_metadata(body)['schema_org_types'])&medical));source=file;break
    link_source=provenance.loc[(r.page_id,'link_header')]
    if link_source.source_mode=='direct_study_client' and link is not None:
        for file in json.loads(link_source.source_files_json):
            record=json.loads(Path(file).read_text());h=record.get('http') or record.get('response') or {}
            if h.get('status')==200:
                links=parse_links((h.get('headers') or {}).get('link',''),h.get('url') or record['url'])
                link=float(any(set(z['rels'])&{'alternate','service-doc','service-desc','describedby','license'} for z in links));break
    rows.append({'page_id':r.page_id,'narrow_healthcare_types':narrow,'minimal_link_relations':link,'healthcare_source_file':source})
pd.DataFrame(rows).to_csv(REC/'measurement_sensitivity_inputs.csv',index=False)
print('Source-specific sensitivity inputs:',len(rows))
