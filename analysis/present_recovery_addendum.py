"""Add recovery provenance, unresolved reasons and measurement sensitivities to report/workbook."""
import base64
import gzip
import html
import json
import os
import re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from recovery_resources import parse_links
from recovery_html import extract_metadata

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get('ARO_ANALYSIS_OUT',ROOT/'outputs/analysis_2026_11_28_recovered')).resolve()
REC=Path(os.environ.get('ARO_RECOVERY_BUNDLE',ROOT/'outputs/composite_recovery_2026_11_28')).resolve()
BASE=ROOT/'outputs/analysis_2026_11_28'
summary=json.loads((REC/'final_summary.json').read_text());coverage=pd.read_csv(REC/'component_recovery_coverage.csv')
stages=pd.read_csv(OUT/'recovery_score_sensitivities.csv');gaps=pd.read_csv(REC/'unresolved_components.csv')
provenance=pd.read_csv(REC/'component_provenance.csv');statuses=pd.read_csv(REC/'url_recovery_status.csv')
scores=pd.read_csv(OUT/'composite_url_scores.csv')
definition_updates={
 'retrieval_allowed':'5 points when full archived or direct robots rules permit all three plan tokens at the observed path/query: OAI-SearchBot, Claude-User and PerplexityBot.',
 'sitemap':'5 points for a provider-confirmed sitemap or valid XML in the finite direct panel. Denials, transport failure and unresolved external declarations are unknown. A negative finite panel is not site-wide absence.',
 'link_header':'5 points for an aligned provider flag or a parsed direct target-document Link header with a relation in the frozen protocol. Direct headers supplement only previously unresolved cells.',
 'markdown':'10 points for an aligned provider or direct target-document Accept text/markdown negotiation observation. /index.md fallback remains unmeasured.',
 'llms_within_ceiling':'5 points for text llms.txt with estimated tokens <=32,768. Estimate ceil(original worker recorded content_length/4) or ceil(new body bytes/4). Confirmed resource absence is zero; denied/failed/truncated observations remain unknown.',
 'temporal':'5 points for a parseable Last-Modified from measured HTTP or browser response, JSON-LD dateModified or a visible update date. Presence, not recency. Includes 41 documented archived header corrections.',
 'protocol':'10 points for any provider-checked manifest, minimally structured JSON in the finite direct path panel, or observed nonempty WebMCP toolname. Zero requires the tested panel and WebMCP all observed negative; not full protocol conformance.'}
dictionary=pd.read_csv(OUT/'composite_variable_dictionary.csv');old_definitions=dict(zip(dictionary.component,dictionary.definition))
dictionary['definition']=[definition_updates.get(k,v) for k,v in zip(dictionary.component,dictionary.definition)]
dictionary.to_csv(OUT/'composite_variable_dictionary.csv',index=False)
measurement_inputs=pd.read_csv(REC/'measurement_sensitivity_inputs.csv').set_index('page_id')
complete=scores[scores.strict_composite.notna()].copy();medical={'Hospital','MedicalOrganization','Physician','MedicalClinic','MedicalBusiness'}
prov=provenance.set_index(['page_id','component']);paired=[]
for _,r in complete.iterrows():
    narrow=measurement_inputs.loc[r.page_id,'narrow_healthcare_types']
    narrow=None if pd.isna(narrow) else float(narrow)
    link_minimal=measurement_inputs.loc[r.page_id,'minimal_link_relations']
    link_minimal=float(r.link_header) if pd.isna(link_minimal) else float(link_minimal)
    paired.append({'page_id':r.page_id,'strict_composite':r.strict_composite,
                   'narrow_healthcare_types':r.strict_composite-8*(r.healthcare_jsonld-narrow) if narrow is not None else np.nan,
                   'minimal_direct_link_relations':r.strict_composite-5*(r.link_header-link_minimal)})
paired=pd.DataFrame(paired);paired.to_csv(OUT/'recovery_measurement_sensitivity_scores.csv',index=False)
measurement=[]
for name in ['strict_composite','narrow_healthcare_types','minimal_direct_link_relations']:
    rows=paired.dropna(subset=[name]);delta=rows[name]-rows.strict_composite
    measurement.append(dict(analysis=name,paired_urls=len(rows),median=rows[name].median(),q1=rows[name].quantile(.25),q3=rows[name].quantile(.75),
        changed_scores=int(delta.abs().gt(1e-10).sum()),mean_change=delta.mean(),max_absolute_change=delta.abs().max(),
        spearman_with_primary=spearmanr(rows[name],rows.strict_composite).statistic))
measurement=pd.DataFrame(measurement);measurement.to_csv(OUT/'recovery_measurement_sensitivities.csv',index=False)

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,axes=plt.subplots(1,2,figsize=(13,8));positions=np.arange(len(coverage))
axes[0].barh(positions,coverage.baseline_observed,color='#B8C9D7',label='Original baseline')
axes[0].barh(positions,coverage.final_observed-coverage.baseline_observed,left=coverage.baseline_observed,color='#3776A1',label='Net additional determinate cells')
axes[0].set_yticks(positions,coverage.component);axes[0].invert_yaxis();axes[0].set_xlim(0,1204)
axes[0].set_xlabel('Listed-address targets with a determinate component');axes[0].set_title('A. Component coverage; unknown is not zero',loc='left',fontweight='bold')
states=gaps.state.value_counts();axes[1].barh(np.arange(len(states)),states.values,color='#C0783B');axes[1].set_yticks(np.arange(len(states)),['inconclusive representation / panel' if x=='unknown' else x.replace('_',' ') for x in states.index]);axes[1].invert_yaxis()
axes[1].set_xlabel('Unresolved component cells (15 per address)');axes[1].set_title('B. Why cells remain unresolved',loc='left',fontweight='bold')
fig.text(.5,.018,'Recovery combines saved archives and a later targeted study-client wave. These changes are evidence coverage, not longitudinal website improvement.',ha='center',fontsize=8)
fig.legend(*axes[0].get_legend_handles_labels(),frameon=False,loc='lower center',bbox_to_anchor=(.30,.045),fontsize=8)
fig.tight_layout(rect=(0,.13,1,1),w_pad=3)
for ext in ['png','svg']:fig.savefig(OUT/f'figure_6_recovery.{ext}',dpi=200,bbox_inches='tight',facecolor='white')
plt.close(fig)

def table(df):return df.to_html(index=False,border=0,classes='data',na_rep='Unavailable',float_format=lambda x:f'{x:,.2f}')
encoded=base64.b64encode((OUT/'figure_6_recovery.png').read_bytes()).decode()
rules=[
 'The original delivered baseline is retained separately. This update fills unresolved cells from deterministic archive selection and a later direct-check wave. It does not create new Lighthouse or Cloudflare scans or replace their vendor scores.',
 'The original 15 component weights and four 25-point domains are unchanged. Unknowns remain unknown. Confirmed absence of a tested convention can score zero; denial, transport failure, truncation or an incompatible document cannot.',
 'Two documented extraction corrections affect 54 original cells: 13 denied-Markdown results formerly coded as resolved negatives become unresolved unless independently resolved, and 41 temporal false negatives receive the valid Last-Modified header already retained from a measured browser response. The 41 temporal corrections affect no originally complete score. The amendment is post-collection and is not a preregistration.',
 'Latest matching production archive attempts were selected without filtering for success. Pilot and superseded engineering technical runs are excluded. Endpoint-level archived negatives can resolve a finite panel without a new request.',
 'Direct HTTP requests use the identifying study User-Agent. Browser visits are limited to missing browser-derived observations. Certificate validation stays enabled; no commercial-bot impersonation, authentication, CAPTCHA solving or patient-task interaction is used.',
 'The supplemented score is a best-available, mixed-wave evidence composite. Components can span November 18–28 and different observing clients. It is not a contemporaneous full-cohort rescan. Stage medians use different complete-case samples and cannot be interpreted as website improvement.',
 'Complete-case coverage remains selective. Source-scope/status-conflict exclusion and no-direct-component sensitivities are reported. Neither removes all client heterogeneity, destination uncertainty or missing-not-at-random bias; do not extrapolate the complete-subset median to all programs.',
 'A metadata endpoint is checked against a finite, versioned path panel. Direct protocol positives require minimal JSON structure, not full standards conformance or working authenticated operations. A negative panel does not prove that no API, MCP server or other protocol exists elsewhere. MCP discovery conventions are evolving.',
 'Link relations in the direct parser are explicit in the frozen protocol. The parser agrees with the provider flag in all 561 retained paired 2xx observations (84 positive, 477 negative). That is internal method agreement, not external validation. A narrower relation-set sensitivity shows the effect of additional direct relations.',
 'The primary plan-listed JSON-LD signal includes generic Organization and FAQPage types. It does not establish healthcare-specific markup or clinical information accuracy. A narrower five-medical-type sensitivity is reported on the same complete-score sample.',
 'The llms.txt ceiling uses approximate tokens, not a tokenizer: recorded original worker length or measured new response bytes divided by four and rounded up. The primary ceiling remains 32,768; the original ceiling sensitivities are retained.',
 'Invalid/non-web strings, non-HTML targets, very short rendered text and incompatible document comparisons have explicit residual reasons. No address was silently corrected, no program record was dropped to improve coverage, and no missing feature was imputed zero.',
 'Raw browser/session captures remain local with hashes. The repository includes the exported measured features, cell-level provenance, endpoint status/decision evidence, code, protocols, assumptions and portable statistical rerun inputs. This supports statistical reproduction; raw-archive extraction requires the original archive tree.'
]
section=f'''<section id="recovery-audit"><h2>Recovery audit: archives and targeted missing-variable checks</h2>
<p><strong>{summary['final_complete']:,} of 1,204 listed addresses now have complete 15-component scores; {summary['remaining_incomplete_urls']:,} remain incomplete.</strong> The archive-only supplement covers {summary['archive_complete']:,}. The source-scope-qualified sensitivity covers {summary['scope_qualified_complete']:,}. Six invalid/non-web entries remain in the frame.</p>
<p>Vendor/component analyses below retain the frozen baseline. The supplemental wave updates the composite and its dependent endpoints. This is an exploratory technical signal index, not a validated clinical or agent-task outcome.</p>
<h3>Coverage and selected-sample score sensitivity</h3>{table(stages)}
<img src="data:image/png;base64,{encoded}" alt="Recovery coverage and unresolved reasons">
<h3>Component completeness</h3>{table(coverage)}
<h3>Measurement-definition sensitivities</h3>{table(measurement)}
<p>These measurement sensitivities keep the same available paired addresses. The narrower healthcare-type rule excludes generic Organization/FAQPage. The narrower Link rule uses alternate, service-doc, service-desc, describedby and license for direct-client cells.</p>
<h3>Unresolved cells</h3>{table(gaps.groupby(['state','reason'],dropna=False).size().reset_index(name='component_cells'))}
<h3>Collection and provenance</h3>{table(pd.DataFrame(summary['run_summaries']))}
<ol>{''.join('<li>'+html.escape(x)+'</li>' for x in rules)}</ol>
<p>See component_provenance.csv (all 18,060 cells), unresolved_components.csv, url_recovery_status.csv, targeted_protocol.json and measurement_amendment_01.json in the companion data. Source-specific timestamps and hashes support every resolved cell.</p></section>'''
report=(OUT/'analysis_report.html').read_text()
report=re.sub(r'<section id="recovery-audit">.*?</section>','',report,flags=re.S)
report=report.replace('<h2>Added analysis: four-domain aggregate composite</h2>', '<h2>Supplemented four-domain aggregate composite</h2>',1)
report=report.replace('<section id="composite-analysis">',section+'<section id="composite-analysis">',1)
# Replace the baseline-only extraction statements in the composite methods.
report=report.replace('All measurement extraction and statistical analysis is offline.','Statistical analysis and archive reprocessing are offline; the separately documented supplemental collection uses targeted direct checks.')
report=report.replace('Only archived status-resolved original fetch checks can establish absence or a text-file size.','Archived status-resolved fetch checks and the targeted direct follow-up establish the retained text-file observations.')
report=report.replace('Root resources retain original mapped-origin base measurements, including unsuccessful observations.','Original determinate root-resource measurements are retained; unresolved cells receive the documented archive or direct supplement.')
report=report.replace('The first selected page scan is used only for origins without an original base record. ','')
for k,value in definition_updates.items():report=report.replace(html.escape(old_definitions[k],quote=False),html.escape(value,quote=False))
report=report.replace('analysis performed November 28','analysis performed November 28')
(OUT/'analysis_report.html').write_text(report)

work=json.loads((OUT/'workbook_inputs.json').read_text())
for r in work['composite']['component_coverage']:
    if r['component'] in definition_updates:r['definition']=definition_updates[r['component']]
def records(df):return json.loads(df.to_json(orient='records'))
work['recovery']={'summary':summary,'coverage':records(coverage),'stages':records(stages),'measurement_sensitivities':records(measurement),
                 'unresolved':records(gaps),'provenance':records(provenance),'rules':rules}
(OUT/'workbook_inputs.json').write_text(json.dumps(work,ensure_ascii=False,allow_nan=False)+'\n')
(OUT/'recovery_methods.txt').write_text('\n\n'.join(rules)+'\n')
print(json.dumps({'strict_complete':summary['final_complete'],'scope_qualified_complete':summary['scope_qualified_complete'],
                  'measurement_sensitivities':records(measurement),'recovery_workbook_sheets':'Recovery overview, Unresolved variables, Component provenance'},indent=2))
