"""Append the new composite analysis while retaining the prior vendor analysis."""
import base64
import html
import json
import os
import re
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1];OUT=Path(os.environ.get('ARO_ANALYSIS_OUT',ROOT/'outputs/analysis_2026_11_28')).resolve()
def read(n):return pd.read_csv(OUT/n)
result=json.loads((OUT/'composite_results.json').read_text());spec=json.loads((OUT/'composite_scoring_spec.json').read_text())
d=read('composite_url_scores.csv');summ=read('composite_summary.csv');coverage=read('composite_component_coverage.csv')
models=read('composite_models.csv');corr=read('composite_correlations.csv');sens=read('composite_sensitivities.csv')
strict=d[d.strict_composite.notna()]
primary=summ[summ.unit.eq('Listed URL')].iloc[0];qualified=summ[summ.unit.eq('Listed URL')].iloc[1]
keys=['access_governance','machine_delivery','semantic_js','protocols_trust']
names=['Access and bot governance','Machine-readable delivery','Semantic and JS interpretability','Protocols and trust signals']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
BLUE='#3776A1';ORANGE='#C0783B';NAVY='#263D53'
def figsave(fig,name):
    fig.savefig(OUT/(name+'.png'),dpi=200,bbox_inches='tight',facecolor='white')
    fig.savefig(OUT/(name+'.svg'),bbox_inches='tight',facecolor='white');plt.close(fig)
fig,ax=plt.subplots(2,2,figsize=(12,8.5))
ax[0,0].hist(strict.strict_composite,bins=np.arange(0,105,5),color=BLUE)
ax[0,0].axvline(primary['median'],color=ORANGE,linestyle='--')
ax[0,0].set(xlabel='Strict composite (0–100)',ylabel='Listed URL targets',xlim=(0,100))
ax[0,0].set_title(f'A. Complete composite scores (n={len(strict)})',loc='left',fontweight='bold')
labels=['Access /\ngovernance','Machine\ndelivery','Semantic /\nJS','Protocols /\ntrust']
box=ax[0,1].boxplot([strict[k+'_score'] for k in keys],labels=labels,patch_artist=True,showfliers=False)
for b in box['boxes']:b.set_facecolor('#D6E4EE')
ax[0,1].set(ylabel='Domain points (0–25)',ylim=(-1,26))
ax[0,1].set_title('B. Domains in the same complete-score subset',loc='left',fontweight='bold',fontsize=10)
ax[1,0].hist(d.observed_points,bins=np.arange(0,106,5),color=BLUE)
ax[1,0].set(xlabel='Observed possible points out of 100',ylabel='Listed URL targets')
ax[1,0].set_title('C. Measurement completeness (all 1,204 URLs)',loc='left',fontweight='bold')
u=d.sort_values('page_id').dropna(subset=['normalized_request_url']).drop_duplicates('normalized_request_url').dropna(subset=['strict_composite','lh_accessibility'])
ax[1,1].scatter(u.strict_composite,u.lh_accessibility,s=12,alpha=.35,color=BLUE)
rho=corr[corr.x.eq('strict_composite')&corr.y.eq('lh_accessibility')].iloc[0]
ax[1,1].text(.04,.06,f"ρ = {rho.rho:.2f}; n = {int(rho.n)} unique addresses\n95% cluster CI {rho.ci_low:.2f} to {rho.ci_high:.2f}",transform=ax[1,1].transAxes)
ax[1,1].set(xlabel='Strict composite (0–100)',ylabel='Lighthouse accessibility (0–100)',xlim=(0,100),ylim=(0,103))
ax[1,1].set_title('D. Accessibility alignment',loc='left',fontweight='bold')
fig.tight_layout(pad=2.1);figsave(fig,'figure_4_composite')

def term(t):
    if 'T.academic' in t:return 'Academic vs NCI'
    if 'T.large_community' in t:return 'Large community vs NCI'
    if 'T.small_community' in t:return 'Small community vs NCI'
    return {'C(edge_group)[T.other_or_not_detected]':'Other/no header signal vs Cloudflare',
            'rural_indicator':'Rural (RUCA)','safety_net_indicator':'Safety-net','path_or_query':'Listed path/query',
            'institutional_subdomain':'Institutional subdomain'}.get(t,t)
m=models[models.model.eq('MixedLM')&models.term.ne('Intercept')].copy()
fig,axis=plt.subplots(figsize=(10.5,5.4));y=np.arange(len(m))
axis.errorbar(m.estimate,y,xerr=[m.estimate-m.ci_low,m.ci_high-m.estimate],fmt='o',color=BLUE,capsize=3)
axis.set_yticks(y,m.term.map(term));axis.invert_yaxis();axis.axvline(0,color='#CFD7DE')
axis.set_xlabel('Adjusted composite-point difference (95% model-based CI)')
axis.set_title(f"Composite random-intercept model: {int(m.program_n.iloc[0])} programs, {int(m.clusters.iloc[0])} domains",fontsize=12)
fig.text(.5,.015,'Complete-case subset; random intercept for mapped registrable domain. Exploratory associations.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.045,1,1));figsave(fig,'figure_5_composite_model')

definitions={
 'access_http':'10 points for observed raw HTTP 200 without a recorded challenge signature; non-200 scores zero, unresolved transport is unknown.',
 'robots_present':'5 points for a readable, parseable robots.txt at the observed origin. 404/410 is absent; 403/429/5xx is unknown.',
 'retrieval_allowed':'5 points when archived full robots rules permit all three plan tokens at the observed page path/query: OAI-SearchBot, Claude-User and PerplexityBot.',
 'content_signal':'5 points for a Content-Signal directive in the origin robots.txt. Presence is scored regardless of whether the directive permits or limits use.',
 'sitemap':'5 points for the origin-level valid sitemap check. Incomplete, denied or failed resource fetches are not coded absent.',
 'link_header':'5 points for the aligned Cloudflare target-document agent-useful RFC 8288 Link check. The passive collector did not retain Link headers.',
 'markdown':'10 points for the aligned Cloudflare target-document Markdown negotiation check. The separate /index.md fallback was not measured.',
 'llms_within_ceiling':'5 points for an archived text llms.txt with estimated tokens <=32,768. Estimate = ceil(recorded content_length/4). Confirmed 404/410 is absent; unresolved status/length stays unknown.',
 'ssr_ratio':'10 times min(raw HTTP main-text Unicode characters / rendered main-text characters, 1). Require matched final URLs and >=50 rendered tokens.',
 'healthcare_jsonld':'8 points for parseable explicit Schema.org JSON-LD containing Hospital, MedicalOrganization, Physician, FAQPage, Organization, MedicalClinic or MedicalBusiness. Syntax/type detection is not full schema validation.',
 'semantic_controls':'7 times the mean of main landmark, nav landmark, exactly one visible H1, and structurally labeled-control proportion. The control proportion is 1 when no eligible controls exist.',
 'canonical':'5 points for at least one syntactically valid HTTP(S) canonical link. Destination equivalence is not checked.',
 'temporal':'5 points for parseable Last-Modified, JSON-LD dateModified, update-labeled time datetime, or an Updated/Modified/Reviewed date in archived visible main text. This measures presence, not recency.',
 'protocol':'10 points for any checked MCP server card, API catalog, OAuth discovery/protected-resource manifest, or nonempty WebMCP toolname attribute. Zero requires all options observed negative.',
 'html_efficiency':'5 times min(clean raw HTTP main-text UTF-8 bytes / raw HTML bytes, 1). This is a linearly scaled text/HTML efficiency measure, not model-specific token cost.'}
rules=coverage.copy();rules['definition']=rules.component.map(definitions)
rules.to_csv(OUT/'composite_variable_dictionary.csv',index=False)
auxiliary={
 'strict_composite':'Sum of the 15 weighted observed fractions. Missing unless all 100 possible points were observed.',
 'coverage_qualified_composite':'Sum of four observed-domain fractions rescaled to 25 each. Requires >=20/25 observed possible points in every domain; changes effective weights.',
 'observed_points':'Sum of maximum weights for components whose measurement is determinate, including measured zeros. Information coverage, not earned points.',
 'lower_bound':'Known earned points with all unknown components at zero. Missing-data identification bound, not an imputed score or confidence interval.',
 'upper_bound':'Known earned points plus maximum weights for all unknown components. Missing-data identification bound, not a confidence interval.',
 'main_landmarks':'Count of main/role=main elements in archived rendered HTML after attribute/inline-style hiding checks. External CSS cannot be reconstructed.',
 'nav_landmarks':'Count of nav/role=navigation elements under the same structural hiding checks.',
 'eligible_controls':'Non-hidden input, button, select and textarea elements in archived rendered HTML; input type=hidden excluded.',
 'labeled_controls':'Eligible controls with structural aria-label/aria-labelledby, associated or wrapping label, or native button/input naming evidence.',
 'control_label_fraction':'Structurally labeled / eligible controls; defined as 1 if no eligible controls exist. Not the full accessible-name algorithm.',
 'raw_main_text_characters':'Unicode character count of clean main text from the standalone HTTP archive.',
 'rendered_main_text_characters':'Unicode character count of archived visible main text from the browser navigation.',
 'same_navigation_ssr_ratio':'Capped initial-browser-response / rendered main-text character ratio; sensitivity, separate from the primary HTTP/rendered ratio and token overlap.',
 'page_html_kb':'Standalone raw HTTP HTML body bytes / 1024, when HTTP HTML measurement is usable.',
 'estimated_html_tokens':'ceil(raw HTML bytes / 4), an approximate size proxy, not tokenizer output.',
 'llms_estimated_tokens':'ceil(recorded original fetch-check content_length / 4); approximate and unavailable without status/length-resolved archived text evidence.',
 'cms_signatures':'Nonexclusive WordPress, Drupal, Sitecore, Adobe AEM and Next.js markup/path signatures. A heuristic, not verified CMS identification.',
 'edge_signal':'Vendor token detected in the archived HTTP Server header, or not_detected. No detection does not establish the absence of a CDN/WAF.',
 'policy_class':'Precise path-specific categories for the three plan tokens and three training tokens. These do not classify whole-site bans or institutional intent.',
 'all_retrieval_blocked':'All three exact plan tokens denied by archived rules at the observed path/query; missing if the rules are indeterminate.',
 'functional_accessibility':'HTTP 200 without recorded challenge AND all plan tokens permitted by archived path rules AND HTTP/rendered character ratio >=0.50. Three-valued logic preserves unknowns.',
 'functional_user_fetcher_sensitivity':'Same criterion with ChatGPT-User, Claude-User and Perplexity-User instead of the plan token set.',
 'root_resource_alignment':'An archived origin source record exists for the observed origin. Individual resource checks are additionally filtered to actual resource-request origin.',
 'vendor_page_alignment':'The selected usable Cloudflare report final document matches the observed HTTP page document; individual page-check evidence is also checked where available.',
 'origin_source_file':'Path of the fixed retained original base-origin report, or first selected page report only when no base-origin record exists. Full archive hash is in composite_evidence_manifest.json.',
 'origin_observation_time':'Timestamp of that archived origin report. It can precede the current page observation; this is not a same-day snapshot.',
 'archetype':'Exclusive plan-inspired classification with explicitly added precedence. Unknown criteria and uncovered cases retain residual categories.'}
pd.DataFrame([dict(field=k,definition=v) for k,v in auxiliary.items()]).to_csv(OUT/'composite_auxiliary_dictionary.csv',index=False)

methods=[
 'The composite is an exploratory post-collection operationalization of the supplied Markdown plan, with four equally weighted 25-point domains and 15 weighted components. The plan did not fully specify scaling, token ceiling or semantic subweights; those assumptions are explicit in composite_scoring_spec.json and the variable dictionary. This is not a validated clinical or agent-task outcome.',
 f"Strict scores require all 100 possible points to be observed. They are available for {int(primary.n)} of 1,204 listed URLs ({100*primary.n/1204:.1f}%). Their median is {primary['median']:.1f} (IQR {primary.q1:.1f}–{primary.q3:.1f}); the cluster-bootstrap median CI is {primary.median_ci_low:.1f}–{primary.median_ci_high:.1f}. This selected complete-case subset is not a population-wide readiness estimate.",
 f"The secondary coverage-qualified score requires at least 20 of 25 possible points observed in each domain, then prorates each domain separately to 25. It covers {int(qualified.n)} URLs. This shifts weights among measured components and is a sensitivity score, not the strict composite. Every URL also receives a lower bound (known earned points) and upper bound (known earned plus all unknown possible points); the bounds are identification ranges, not confidence intervals.",
 'Raw and rendered main text come from archived extraction evidence. The primary SSR component is the capped character-length ratio specified by the plan, not multiset token overlap. A sensitivity replaces it with the same-navigation initial/rendered character ratio. HTML efficiency is a UTF-8 byte ratio. Main-text selection remains an automated heuristic.',
 'Semantic control labels are structural proxies from archived rendered HTML. They recognize aria-label/aria-labelledby, associated labels, and native button/input names. Hidden attributes and inline styles are excluded; external CSS, shadow DOM and the full accessible-name algorithm cannot be reconstructed. Semantic points are split equally across four signals; an all-or-nothing semantic sensitivity is also reported.',
 'Root resources retain original mapped-origin base measurements, including unsuccessful observations. The first selected page scan is used only for origins without an original base record. Root resource URLs must match the observed page origin; no shared-domain permission inference is used. The root and current page observations span multiple collection waves, not a single contemporaneous snapshot.',
 'Exact-path robots permission is re-evaluated offline from the full archived processor rules, using case-insensitive bot names, wildcard fallback, longest matching URI rule, Allow on ties, percent-encoding normalization, * and terminal $. A 404/410 robots resource is treated as no rules; denied/rate-limited/server-error resources remain unknown. These are declared policies, not access authorization or observed behavior of the named commercial bots.',
 'Lighthouse notApplicable for llms.txt is not recoded as absence: the pinned code applies it to multiple client-error statuses, including 403. Only archived status-resolved original fetch checks can establish absence or a text-file size. The 32,768 estimated-token ceiling is varied to 8,192 and 131,072 on the same complete subset.',
 'Functional accessibility requires raw HTTP 200 without a recorded challenge, all three plan tokens permitted at the observed path, and capped raw/rendered text ratio >=0.50. Any observed failed requirement is a negative result; otherwise missing prerequisites leave the result unknown. The named-bot policy and content observations are cross-wave proxies, not a live commercial-agent test. A ChatGPT-User/Claude-User/Perplexity-User token-set sensitivity is separate.',
 'Archetypes use added precedence: access/policy-blocked, JS-Opaque, Agent-Ready, then SEO-Solid/Agent-Passive. Four source definitions overlap and do not cover all outcomes. Unknown preceding criteria, other observed HTTP failures, and uncovered/incomplete cases remain explicit residual categories rather than forced assignments. WAF-Walled includes robots refusal by plan definition and does not establish a WAF vendor or intent.',
 'Composite models use the four existing study tiers, RUCA rurality, safety-net status, path/query, subdomain syntax and Cloudflare-versus-other/not-detected server-header signal. The server-header proxy does not verify WAF presence/absence; CMS signatures are non-scored heuristics. No RUCC, SVI or new external-sector data were invented.',
 'The strict composite is modeled both by cluster-robust OLS and by a REML random-intercept model using mapped registrable domains only when they match the observed origin. Functional accessibility uses a binomial GLM with clustered standard errors. Coverage-qualified OLS is secondary. Model diagnostics, variances, complete-case denominators and warnings are exported. Within-model predictor p values receive BH q values.',
 'Alternative scoring drops the emerging protocol-manifest component and rescales its remaining trust-domain points to 25, uses all-or-nothing semantics, swaps the SSR representation, and varies the estimated llms token ceiling. Ranking correlations use the same available paired addresses. Vendor/composite correlations share measurements and are not independent validation.',
 'All measurement extraction and statistical analysis is offline. Original archives, inputs and prior vendor-score results remain unchanged. Source hashes cover every archived evidence file used. The portable package reproduces scoring and models from exported measurements; rerunning the optional extraction requires the original workspace archives.'
]
def table(df,cols,labels=None,formats=None):
    df=df[cols].copy()
    for key,fn in (formats or {}).items():df[key]=df[key].map(fn)
    df.columns=labels or cols
    return df.to_html(index=False,escape=True,na_rep='Unavailable',border=0,classes='data')
def f(x):return 'Unavailable' if pd.isna(x) else f'{x:,.1f}'
def img(n):return '<img alt="'+n+'" src="data:image/png;base64,'+base64.b64encode((OUT/n).read_bytes()).decode()+'">'
summary=summ[summ.unit.eq('Listed URL')].copy();summary['metric']=summary.metric.replace(dict(zip([k+'_score' for k in keys],names))|{'strict_composite':'Strict aggregate composite (0–100)','coverage_qualified_composite':'Coverage-qualified sensitivity (0–100)'})
functional=read('composite_functional_accessibility.csv');arc=read('composite_archetypes.csv')
policy_classes=d.policy_class.value_counts(dropna=False).rename_axis('path_policy_class').reset_index(name='listed_url_n')
policy_classes.to_csv(OUT/'composite_policy_classes.csv',index=False)
model_inventory=pd.DataFrame(result['model_inventory']);display=models.copy();display['term']=display.term.map(term)
section=f'''<section id="composite-analysis"><h2>Added analysis: four-domain aggregate composite</h2>
<p><strong>The strict composite median is {primary['median']:.1f}/100 (IQR {primary.q1:.1f}–{primary.q3:.1f}), based on {int(primary.n)} URLs with all components observed.</strong> The four domains each contribute 25 points. This is an exploratory operationalization of the plan, with assumptions documented below. It is distinct from the retained Lighthouse and Cloudflare scores.</p>
<p>Complete scores cover {100*primary.n/1204:.1f}% of the 1,204 listed URLs. Unavailable checks are not set to zero. The coverage-qualified sensitivity covers {int(qualified.n)} URLs, with a median of {qualified['median']:.1f}. Remaining records retain explicit score ranges. Results cannot be extrapolated to all programs without addressing this selective completeness.</p>
{table(summary,['metric','n','missing_n','median','q1','q3','median_ci_low','median_ci_high'],['Composite / domain','Observed URLs','Unavailable','Median','Q1','Q3','Median CI low','Median CI high'],{k:f for k in ['median','q1','q3','median_ci_low','median_ci_high']})}
<p>Domain rows use their own complete-domain samples; their medians should not be added. The figure compares domains within the same complete-composite subset.</p>
{img('figure_4_composite.png')}
<h3>Functional accessibility and archetypes</h3>
{table(functional,['unit','endpoint','observed_n','pass_n','unknown_n','pass_rate'],['Unit','Operationalized endpoint','Determinate','Pass','Unknown','Pass share among determinate'],{'pass_rate':lambda x:f'{100*x:.1f}%'})}
<p>These endpoints combine study-User-Agent HTTP observations, archived declared robots policies and text exposure. They do not measure actual success of the named commercial agents.</p>
{table(arc,['archetype','listed_url_n'],['Exclusive classification with added precedence','Listed URLs'])}
<p>Declared policy categories describe the observed page path/query, not whole-site bans or institutional intent.</p>
{table(policy_classes,['path_policy_class','listed_url_n'],['Declared policy at observed path/query','Listed URLs'])}
<h3>Composite models and alignment</h3>
{img('figure_5_composite_model.png')}
{table(model_inventory,['outcome','model','program_n','clusters','status'],['Outcome','Model','Complete programs','Clusters / domains','Status'])}
{table(display,['outcome','model','term','unit','estimate','ci_low','ci_high','p_value','q_value'],['Outcome','Model','Predictor','Unit','Estimate','CI low','CI high','p','BH q'],{k:lambda x,k=k:'Unavailable' if pd.isna(x) else '<0.001' if k in ['p_value','q_value'] and x<.001 else f'{x:.3f}' for k in ['estimate','ci_low','ci_high','p_value','q_value']})}
{table(corr,['x','y','n','clusters','rho','ci_low','ci_high'],['Score 1','Score 2','Unique addresses','Clusters','Spearman rho','CI low','CI high'],{k:lambda x:'Unavailable' if pd.isna(x) else f'{x:.3f}' for k in ['rho','ci_low','ci_high']})}
<h3>Scoring sensitivity</h3>
{table(sens,['analysis','n','median','q1','q3','mean_change_vs_strict','max_absolute_change'],['Scoring rule','URLs','Median','Q1','Q3','Mean change','Max absolute change'],{k:f for k in ['median','q1','q3','mean_change_vs_strict','max_absolute_change']})}
<h3>Variable definitions and coverage</h3>
{table(rules,['component','domain','max_points','observed_n','unavailable_n','definition'],['Component','Domain','Maximum points','Observed URLs','Unavailable','Rule / assumption'])}
<h3>Composite methods and interpretation</h3><ol>'''+''.join('<li>'+html.escape(m)+'</li>' for m in methods)+'''</ol>
<p>Technical references: <a href="https://www.rfc-editor.org/rfc/rfc9309.html">RFC 9309 robots rules</a> and <a href="https://developer.chrome.com/docs/lighthouse/agentic-browsing/llms-txt">Lighthouse llms.txt documentation</a>. The installed pinned Lighthouse 13.6.0 source was inspected for its client-error/not-applicable behavior. The supplied plan determines the four-domain weights.</p></section><h2>Retained vendor-score and component analyses</h2>'''

snapshot=OUT/'pre_composite_snapshot'
baseline=(snapshot/'analysis_report.html').read_text() if (snapshot/'analysis_report.html').exists() else (OUT/'analysis_report.html').read_text()
if 'id="composite-analysis"' in baseline:raise RuntimeError('A baseline report is required; run present_listed_url_analysis.py first')
baseline=baseline.replace('CoC/NCI website audit: updated analysis','CoC/NCI website audit: composite and component analyses',1)
baseline=baseline.replace('Saved listed-URL measurements · Separate scores and components','Four-domain exploratory composite added · Existing vendor analyses retained',1)
baseline=baseline.replace('<p>Median scores are',section+'<p>Median scores are',1)
old='The standalone four-domain composite, exact functional endpoint, intent classification, archetypes, RUCC/SVI models, cross-sector comparisons and manual-validation kappa are not estimated. The supplied plan is a reference; its anticipated findings and IRB/exemption claims are not analysis evidence. No new composite, readiness cutoff or clinical validation is asserted.'
baseline=baseline.replace(html.escape(old),html.escape('The composite addendum adds the four-domain score, operationalized functional accessibility, partial archetype classification and random-intercept model. Intent, RUCC/SVI models, cross-sector comparisons and manual-validation kappa remain unavailable. The supplied plan’s anticipated findings and IRB/exemption claims are not analysis evidence.'))
work=(snapshot/'workbook_inputs.json') if (snapshot/'workbook_inputs.json').exists() else OUT/'workbook_inputs.json'
wb=json.loads(work.read_text());endpoints=wb['endpoint_status']
for e in endpoints:
    if e['endpoint']=='Proposed four-domain composite index':e.update(status='Added: exploratory strict and coverage-qualified scores',reason=f"Four domains x 25 points; strict n={int(primary.n)}, qualified n={int(qualified.n)}. Scaling, estimated token ceiling and semantic weights are explicit post-collection assumptions.")
    elif e['endpoint']=='Functional Agent Accessibility':e.update(status='Added: operationalized archived-evidence endpoint',reason='HTTP 200 without recorded challenge + path-specific archived policy for the three plan tokens + raw/rendered character ratio >=0.50. Missing prerequisites remain unknown; no live commercial-agent task test.')
    elif e['endpoint']=='Accessibility–agent readiness alignment':e.update(status='Added: composite/vendor correlations',reason='Strict composite versus Lighthouse accessibility n=329; cluster-bootstrap correlation intervals. Lighthouse is an automated accessibility proxy, not a standalone axe severity count.')
    elif e['endpoint']=='Mutually exclusive four archetypes':e.update(status='Added: partial classification with explicit residuals',reason='Precedence resolves overlaps. Unknown prerequisites, uncovered criteria and other HTTP errors retain separate residual categories.')
    elif e['endpoint']=='Random-intercept composite model':e.update(status='Added: converged REML random-intercept model',reason='306 complete programs across 174 mapped registrable domains, plus clustered OLS and functional-accessibility GLM. Mapping must match observed origin.')
    elif e['endpoint']=='Institutional and geographic associations':e.update(status='Added composite and functional-accessibility models',reason='Four study tiers, RUCA, safety-net, address topology and server-header signal. RUCC/SVI and verified WAF categories remain unavailable.')
    elif e['endpoint']=='Accidental versus intentional AI blocking':e.update(status='Declared policy categories added; intent not inferred',reason='Path-specific named/wildcard refusal and training/retrieval policy categories are described. These do not establish institutional intent or actual commercial-agent access.')
pd.DataFrame(endpoints).to_csv(OUT/'planned_endpoint_status.csv',index=False)
combined=json.loads((OUT/'results.json').read_text())
combined['endpoint_status']=endpoints
combined['composite_analysis']=result
combined['analysis_includes_composite']=True
(OUT/'results.json').write_text(json.dumps(combined,indent=2,allow_nan=False))
newtable=table(pd.DataFrame(endpoints),['endpoint','status','reason'],['Planned analysis','Current status','Reason / available analysis'])
baseline=re.sub(r'(<h2>Planned endpoints and limits</h2>).*?(<h2>Methods and reproducibility</h2>)',lambda m:m[1]+newtable+m[2],baseline,flags=re.S)
(OUT/'analysis_report.html').write_text(baseline)
def records(frame):return json.loads(frame.to_json(orient='records'))
wb['endpoint_status']=endpoints
wb['methods']=[m for m in wb['methods'] if not m.startswith('The standalone four-domain composite')]
wb['methods'].append('The added composite analysis has its own scoring specification, assumptions, denominators and model inventory. Refer to Composite results and Composite rules; baseline vendor analyses remain separate.')
wb['composite']=dict(summary=records(summary),component_coverage=records(rules),urls=records(d),
                      models=records(display),model_inventory=result['model_inventory'],correlations=records(corr),sensitivities=records(sens),
                      functional=records(functional),archetypes=records(arc),methods=methods,
                      strata=records(read('composite_strata.csv')),specification=spec)
(OUT/'workbook_inputs.json').write_text(json.dumps(wb,indent=2,allow_nan=False))
print(json.dumps(dict(composite_section_added=True,strict_scored_urls=int(primary.n),strict_median=primary['median'],qualified_scored_urls=int(qualified.n))))
