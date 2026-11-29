"""Present the frozen comparator analysis as a standalone scientific report."""
import base64,html,json,os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];BUNDLE=Path(os.environ.get('ARO_COMPARATOR_BUNDLE',ROOT/'outputs/comparator_panels_2026_11_28')).resolve();OUT=Path(os.environ.get('ARO_COMPARATOR_OUT',BUNDLE)).resolve();OUT.mkdir(parents=True,exist_ok=True)
read=lambda n:pd.read_csv((OUT if (OUT/n).exists() else BUNDLE)/n)
plan=json.loads((BUNDLE/'analysis_plan.json').read_text());summary=json.loads((OUT/'analysis_summary.json').read_text())
core=read('core_client_comparison.csv');cs=read('core_client_summary.csv');features=read('component_comparison_summary.csv');scores=read('comparator_score_summary.csv');urls=read('comparator_url_measurements.csv');ledger=read('comparator_component_provenance.csv');frame=read('panel_frame.csv')
order=['oncology_programs','oncology_reference','consumer_finance','consumer_travel_retail'];labels={'oncology_programs':'Oncology program addresses','oncology_programs_best_available':'Oncology programs: mixed-source supplement','oncology_programs_direct_only':'Oncology: selected direct endpoint evidence','oncology_reference':'Oncology reference portals','consumer_finance':'Banking / consumer finance','consumer_travel_retail':'Consumer / travel / retail'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,axes=plt.subplots(1,2,figsize=(12,4.8));colors=['#3776A1','#C0783B','#9AA9B5','#D8DFE5'];legend=['Interpretable HTML','Observed restriction','Other response / extraction issue','No response / transport failure']
for ax,client in zip(axes,['http','browser']):
 for j,panel in enumerate(order):
  g=core[core.panel.eq(panel)];n=len(g);measured=g[client+'_state'].eq('measured');blocked=g[client+'_restriction'].eq(1);response=g[client+'_status'].notna();counts=[int(measured.sum()),int(blocked.sum()),int((response&~measured&~blocked).sum()),int((~response).sum())];assert sum(counts)==n
  left=0
  for count,color in zip(counts,colors):ax.barh(j,100*count/n,left=left,color=color);left+=100*count/n
  ax.text(101,j,f'n={n}',va='center',fontsize=8)
 ax.set_yticks(range(4),[labels[x] for x in order]);ax.invert_yaxis();ax.set_xlim(0,116);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel('Percentage of all requested addresses');ax.set_title('Raw HTTP client' if client=='http' else 'JavaScript-enabled browser',loc='left',fontweight='bold')
handles=[plt.Rectangle((0,0),1,1,color=c) for c in colors];fig.legend(handles,legend,loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,0));fig.tight_layout(rect=(0,.14,1,1))
for ext in ['png','svg']:fig.savefig(OUT/f'figure_1_comparator_access.{ext}',dpi=200,bbox_inches='tight',facecolor='white')
plt.close(fig)
keys=['retrieval_allowed','markdown','llms_within_ceiling','link_header','protocol'];panels=['oncology_programs_best_available',*order[1:]];matrix=np.full((4,5),np.nan);annotation=[]
for i,panel in enumerate(panels):
 row=[]
 for j,key in enumerate(keys):
  r=features[features.panel.eq(panel)&features.metric.eq(key)].iloc[0];matrix[i,j]=100*r.rate if pd.notna(r.rate) else np.nan;row.append(f"{int(r.positive)}/{int(r.determinate)}\n? {int(r.unknown)}")
 annotation.append(row)
fig,ax=plt.subplots(figsize=(11,4.6));im=ax.imshow(matrix,cmap='Blues',vmin=0,vmax=100,aspect='auto');ax.set_xticks(range(5),['Declared retrieval\nallowed','Markdown\nnegotiation','llms.txt within\nsize ceiling','Useful Link\nheader','Protocol panel\nor WebMCP']);ax.set_yticks(range(4),[labels[x] for x in panels]);ax.set_title('Positive / determinate observations; ? = unresolved addresses',loc='left',fontweight='bold',pad=15)
for i in range(4):
 for j in range(5):ax.text(j,i,annotation[i][j],ha='center',va='center',color='white' if matrix[i,j]>60 else '#142536',fontsize=10)
fig.colorbar(im,ax=ax,label='Positive among determinate (%)',shrink=.8);fig.tight_layout()
for ext in ['png','svg']:fig.savefig(OUT/f'figure_2_comparator_signals.{ext}',dpi=200,bbox_inches='tight',facecolor='white')
plt.close(fig)

def table(d):return d.to_html(index=False,border=0,classes='data',na_rep='Unknown',float_format=lambda x:f'{x:.2f}')
def image(n):return '<img src="data:image/png;base64,'+base64.b64encode((OUT/n).read_bytes()).decode()+'" alt="'+n+'">'
primary=cs[cs.scope.eq('all_requested_addresses')&cs.metric.isin(['http_restriction','browser_restriction','http_measured_html','browser_measured_html'])].copy();primary.panel=primary.panel.map(labels)
primary['rate_pct']=100*primary.rate;primary['Wilson_low_pct']=100*primary.ci_low;primary['Wilson_high_pct']=100*primary.ci_high
primary=primary[['panel','label','frame_urls','positive','determinate','unknown','rate_pct','Wilson_low_pct','Wilson_high_pct']]
feat=features[~features.panel.eq('oncology_programs_direct_only')&features.metric.isin(keys)].copy();feat.panel=feat.panel.map(labels);feat['rate_pct']=100*feat.rate;feat=feat[['panel','metric','positive','determinate','unknown','rate_pct']]
score=scores[scores.metric.isin(['strict_composite','sector_neutral_composite'])].copy();score.panel=score.panel.map(labels)
missing=ledger[ledger.value.isna()].groupby(['panel','component','reason']).size().reset_index(name='unresolved_cells')
bank=urls[urls.panel.eq('consumer_finance')];retail=urls[urls.panel.eq('consumer_travel_retail')];reference=urls[urls.panel.eq('oncology_reference')]
notes=[
'The 52 URLs and analysis rules were fixed before the study-client wave. No unsuccessful site was replaced. Selection was purposive, not random, traffic-ranked or matched to hospital size. The consumer panel is a proposed upper benchmark, not an assumed high-scoring group.',
'The core collector fingerprint, protocol, Chromium 158.0.8127.37, Node v24.22.3 and identifying User-Agent exactly match the original oncology page run. Resource checks use the unchanged supplement collector, validators, User-Agent and Node v22.14.0. Collection manifests retain dates and hashes.',
'The oncology comparison uses 1,180 distinct valid normalized requested addresses, choosing the first sorted page ID without filtering for success. The original 1,204-string / 1,374-program frame and 636 complete-string scores are unchanged. Comparator counts use one fixed supplied portal per row.',
'Curated currently active brand portals and archival registry-listed oncology addresses differ in selection and possible URL staleness. Differences in transport failure or retrieval cannot be assigned to sector, regulation or anti-agent policy. Root-request oncology strata are reported separately.',
'An observed restriction means HTTP 401/403/429 or the frozen challenge signature. It is a client-specific restriction proxy. Other HTTP errors, missing responses and extraction errors are separate; none alone establishes WAF presence, vendor, intent or a rule applying to all agents.',
'Core-client outcomes are directly comparable. Oncology best-available resource/composite observations combine providers and dates; they are a contextual secondary comparison, not a single identical-wave experiment. The direct-only oncology endpoint sensitivity uses only the missing-variable follow-up and is highly selected with many unobserved panel alternatives.',
'Rows showing restriction prevalence use returned-status denominators and explicitly retain transport unknowns. Interpretable-HTML and transport-outcome rates use all valid requested addresses. Resource positive rates use determinate denominators and show unknowns. Wilson intervals assume independent addresses and are descriptive conditional on this panel; shared NIH affiliation and possible shared technical infrastructure limit that approximation.',
'The original 15-component composite is secondary. The sector-neutral sensitivity excludes the eight-point healthcare JSON-LD term and scales the remaining 92 possible points to 100, requiring all 14 components. It is an explicitly additional comparator sensitivity and changes no original score.',
'Robots permissions are declared exact-path policies for OAI-SearchBot, Claude-User and PerplexityBot. They do not establish the actual behavior or authorization of those bots. llms size uses the frozen approximate byte/4 rule and 32,768 ceiling. Markdown /index.md fallback remains unmeasured.',
'Protocol positives establish minimum discovery JSON structure or an observed WebMCP attribute, not operational API/MCP functionality or complete conformance. Negative results apply only to the finite frozen path panel. External sitemap declarations remain unknown when no same-origin positive resolves the component.',
'Banking and healthcare regulation are not equivalent, and a selected banking panel cannot isolate regulation as the cause of access behavior. No login, forms, purchases, appointment tasks or clinical-accuracy tests were performed.',
'Initial endpoint jobs were frozen after the core run; declared sitemap follow-ups were frozen after the initial resource pass. One earlier unexecuted discovery draft was retained locally and superseded before any such request. No comparator retries or oncology rescans were performed.'
]
header=f'''<h1>External comparator panels: frozen study-client analysis</h1><p>Local study date November 28, 2026. Exact UTC observation times are retained in the collection manifests. Fixed panels: 12 oncology-reference, 20 finance and 20 consumer/travel/retail portals.</p><p><strong>All 52 core visits and {summary['planned_resource_jobs']} resource jobs completed.</strong> “Completed” includes denial, transport and inconclusive outcomes; it does not imply every composite is complete. No Lighthouse or Cloudflare scan was submitted.</p>
<p><strong>Selected banking sites did not universally block this client:</strong> {int(bank.http_measured_html.sum())}/20 yielded interpretable raw HTML and {int(bank.browser_measured_html.sum())}/20 yielded interpretable browser HTML. Observed raw restriction proxies were {int(bank.http_restriction.sum())}/20 for banking, {int(reference.http_restriction.sum())}/12 for reference portals and {int(retail.http_restriction.sum())}/20 for consumer/travel/retail. These observations do not identify a causal regulatory effect.</p>'''
css='body{font:16px/1.55 system-ui,sans-serif;color:#1e2d3b;max-width:1280px;margin:35px auto;padding:0 24px}h1,h2{color:#263d53}table{border-collapse:collapse;font-size:13px;margin:20px 0;width:100%}th,td{text-align:left;padding:8px;border-bottom:1px solid #d9e2e8;vertical-align:top;overflow-wrap:anywhere}th{background:#eaf0f5}img{max-width:100%;height:auto}.scroll{overflow-x:auto}li{margin:10px 0}code{background:#edf2f6;padding:2px 5px}'
report='<!doctype html><html><head><meta charset="utf-8"><title>AgentReady external comparator panels</title><style>'+css+'</style></head><body>'+header+'<h2>Identical core-client access outcomes</h2>'+image('figure_1_comparator_access.png')+table(primary)+'<h2>Machine-readable discovery signals</h2><p>Read the numerator, observed denominator and unknowns together. The oncology row retains mixed-source historical evidence and is not an identical-wave resource comparison.</p>'+image('figure_2_comparator_signals.png')+table(feat)+'<h2>Secondary composite summaries</h2><p>Complete-case samples are small and selective. Scores should not be used to rank whole sectors. The healthcare-specific primary and sector-neutral sensitivity are separately labeled.</p>'+table(score)+'<h2>Fixed panel and source URLs</h2>'+table(frame[['panel','name','target_url','subtype','organization_cluster']])+'<h2>Unresolved comparator cells</h2>'+table(missing)+'<h2>Methods and limits</h2><ol>'+''.join('<li>'+html.escape(x)+'</li>' for x in notes)+'</ol><p>See analysis_plan.json, core_client_comparison.csv, comparator_url_measurements.csv, comparator_component_provenance.csv, comparator_endpoint_decisions.csv, the direct-only oncology sensitivity, verification.json and evidence hashes in the accompanying package.</p></body></html>'
(OUT/'comparator_report.html').write_text(report);(OUT/'methods.txt').write_text('\n\n'.join(notes)+'\n')
print(json.dumps({'report':str(OUT/'comparator_report.html'),'composite_complete_by_panel':summary['composite_complete_by_panel']},indent=2))
