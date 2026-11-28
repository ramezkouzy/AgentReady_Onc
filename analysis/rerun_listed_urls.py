"""Offline, reproducible reanalysis of the completed listed-URL audit.

No network calls or scanner invocations. Original inputs are read-only.
Run from the workspace root: python3 analysis/rerun_listed_urls.py
"""
import csv
import hashlib
import html
import json
import math
import os
import platform
import shutil
import warnings
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import numpy as np
import pandas as pd
import scipy
from scipy import stats
import statsmodels
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = Path(os.environ['ARO_INPUT_BUNDLE']).resolve() if os.environ.get('ARO_INPUT_BUNDLE') else None
PAGE = BUNDLE / 'pages' if BUNDLE else ROOT / 'expanded_audit/runs/pages_full_v2'
VENDOR = BUNDLE / 'vendors' if BUNDLE else ROOT / 'outputs/page_vendor_results'
OUT = Path(os.environ.get('ARO_ANALYSIS_OUT', ROOT / 'outputs/analysis_2026_11_28')).resolve()
OUT.mkdir(exist_ok=True)
SEED = 20261128
B = 2000
TIERS = ['nci', 'academic', 'large_community', 'small_community']
LABELS = {'nci': 'NCI', 'academic': 'Academic', 'large_community': 'Large community',
          'small_community': 'Small community', 'missing': 'Unclassified', 'descriptive': 'Descriptive-only'}


def read(p):
    return pd.read_csv(p, keep_default_na=False, dtype=str)


def num(s):
    return pd.to_numeric(s, errors='coerce')


def boolean(s):
    return s.map({'True': 1., 'False': 0., 'true': 1., 'false': 0.})


def normalized(u):
    try:
        p = urlsplit(u)
        if p.scheme.lower() not in ('http', 'https') or not p.hostname or p.username or p.password:
            return None
        host = p.hostname.lower()
        if ':' in host:
            host = '[' + host + ']'
        port = p.port
        if port and (p.scheme.lower(), port) not in [('https', 443), ('http', 80)]:
            host += ':' + str(port)
        return urlunsplit((p.scheme.lower(), host, p.path or '/', p.query, ''))
    except ValueError:
        return None


def tidy(x):
    if isinstance(x, dict):
        return {str(k): tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [tidy(v) for v in x]
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(x) if math.isfinite(x) else None
    if x is pd.NA:
        return None
    return x


def jsave(name, obj):
    (OUT / name).write_text(json.dumps(tidy(obj), indent=2, allow_nan=False))


def save(name, data):
    pd.DataFrame(data).to_csv(OUT / name, index=False)


def describe(s):
    s = pd.Series(s).dropna().astype(float)
    if not len(s):
        return dict(n=0, mean=None, median=None, q1=None, q3=None)
    return dict(n=len(s), mean=s.mean(), median=s.median(), q1=s.quantile(.25), q3=s.quantile(.75))


def bootstrap(d, fields, statistic, repetitions=B):
    d = d.dropna(subset=fields + ['cluster_id'])
    groups = [g[fields].to_numpy(float) for _, g in d.groupby('cluster_id', sort=True)]
    if len(groups) < 3:
        return None, None
    rng = np.random.default_rng(SEED)
    results = []
    for _ in range(repetitions):
        a = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        if all(np.ptp(a[:, k]) > 0 for k in range(len(fields))) or len(fields) == 1:
            results.append(statistic(a))
    return np.quantile(results, [.025, .975]).tolist() if results else (None, None)


manifest = json.loads((PAGE / 'source_manifest.json').read_text())
SOURCE = BUNDLE / 'cohort' if BUNDLE else Path(manifest['source_directory'])
input_paths = [PAGE / n for n in ['page_metrics.csv', 'program_links.csv', 'origin_policy.csv',
                                  'homepage_reference.csv', 'target_review_flags.csv', 'verification.json']]
input_paths += [VENDOR / n for n in ['page_vendor_metrics.csv', 'cloudflare_checks_long.csv',
                                    'cloudflare_origin_latest.csv', 'lighthouse_audits_long.csv',
                                    'vendor_source_provenance.csv', 'verification.json']]
input_paths += [SOURCE / n for n in ['hospitals.csv', 'websites.csv', 'radar_benchmark.csv', 'codebook.md']]
plan_path = BUNDLE / 'supplied_study_plan.md' if BUNDLE else Path('/Users/ramezkouzy/Downloads/coc_agent_readiness_study_plan.md')
input_paths.append(plan_path)
input_hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in input_paths}
assert json.loads((PAGE / 'verification.json').read_text())['full_run_complete']
assert json.loads((VENDOR / 'verification.json').read_text())['full_run_complete']
p, v, links, h, w = [read(f) for f in [PAGE / 'page_metrics.csv', VENDOR / 'page_vendor_metrics.csv',
                                     PAGE / 'program_links.csv', SOURCE / 'hospitals.csv', SOURCE / 'websites.csv']]
assert len(p) == len(v) == 1204 and len(links) == len(h) == 1374
assert p.page_id.is_unique and v.page_id.is_unique and h.hospital_id.is_unique
assert set(p.page_id) == set(v.page_id)
assert links[links.page_id.ne('')].groupby('page_id').cluster_id.nunique().max() == 1
d = p.merge(v.drop(columns=['listed_url', 'target_url']), on='page_id', validate='one_to_one')
page_clusters = links[links.page_id.ne('')].groupby('page_id').cluster_id.first()
d['cluster_id'] = d.page_id.map(page_clusters)
d['normalized_request_url'] = d.target_url.map(normalized).where(d.url_eligible.eq('True'))
d['mapped_domains'] = d.domain_site_ids.map(json.loads)
d['mapped_domain'] = d.mapped_domains.map(lambda x: x[0] if len(x) == 1 else None)
assert d.mapped_domains.map(len).max() <= 1
d['path_or_query'] = boolean(d.listed_has_path_or_query)
d['browser_measured'] = d['page.browser.state'].eq('measured').astype(float)
d['http_measured'] = d['page.http.state'].eq('measured').astype(float)
for name, col in [('lh_agentic', 'lighthouse.agentic_category_score'),
                  ('lh_accessibility', 'lighthouse.accessibility_score'),
                  ('cf_content', 'cloudflare.content_site_seven_check_score'),
                  ('initial_coverage', 'page.initial_html_token_coverage'),
                  ('http_coverage', 'page.http_to_rendered_token_coverage')]:
    d[name] = num(d[col]) * (1 if name == 'cf_content' else 100)
d['lh_wave'] = d['lighthouse.source_kind'].map(lambda s: 'historical' if s == 'original_project' else 'current')
d['cf_wave'] = d['cloudflare.source_kind'].map(lambda s: 'historical' if s == 'original_project' else 'current')
for c in ['lh_agentic', 'lh_accessibility']:
    assert d.loc[d['lighthouse.state'].ne('measured'), c].isna().all()
assert d.loc[d['cloudflare.state'].ne('measured'), 'cf_content'].isna().all()

feature_defs = [
    ('Any schema.org markup', 'page.rendered_schema_any_format_present', 'bool'),
    ('Medical entity in JSON-LD', 'page.rendered_medical_schema_object_count', 'positive'),
    ('Medical JSON-LD with name, telephone and address', 'page.rendered_medical_schema_name_telephone_address_count', 'positive'),
    ('Invalid JSON-LD block', 'page.rendered_jsonld_invalid_count', 'positive'),
    ('Valid canonical URL syntax', 'page.rendered_canonical_valid_http_count', 'positive'),
    ('Parseable machine-readable date', 'page.rendered_machine_date_iso_count', 'positive'),
    ('Unnamed visible HTTP link', 'page.rendered_unnamed_http_anchor_count', 'positive'),
    ('Generic visible HTTP link name', 'page.rendered_generic_named_http_anchor_count', 'positive'),
    ('Exactly one visible H1', 'page.rendered_h1_count', 'one'),
    ('Main text in initial HTML at least 50%', 'page.initial_html_token_coverage', 'half'),
]
feature_names = {}
for i, (label, col, mode) in enumerate(feature_defs):
    key = 'component_' + str(i + 1)
    s = boolean(d[col]) if mode == 'bool' else num(d[col])
    test = s if mode == 'bool' else s.gt(0) if mode == 'positive' else s.eq(1) if mode == 'one' else s.ge(.5)
    d[key] = pd.Series(test, dtype=float).where(s.notna())
    feature_names[key] = label

# An explicitly limited proxy: no path-specific commercial-bot permission claim.
http_status, browser_status = num(d['page.http.status']), num(d['page.browser.status'])
same = boolean(d['page.clients_same_final_url'])
known_failure = ((http_status.notna() & http_status.ne(200)) |
                 (browser_status.notna() & browser_status.ne(200)))
determinate = (http_status.eq(200) & browser_status.eq(200) & same.eq(1) &
               d.http_coverage.notna() & d.browser_measured.eq(1) & d.http_measured.eq(1))
d['http_content_proxy'] = np.nan
d.loc[known_failure, 'http_content_proxy'] = 0.
d.loc[determinate, 'http_content_proxy'] = d.loc[determinate, 'http_coverage'].ge(50).astype(float)
d['identity_review_flag'] = (d['page.browser.final_host_outside_mapped_domains'].eq('True') |
                             d['page.browser.nonroot_request_ended_at_root'].eq('True') |
                             d.url_eligible.eq('False'))

covars = h[['hospital_id', 'source', 'coc_category', 'tier_score']]
program = links.merge(covars, on='hospital_id', validate='one_to_one').merge(
    d.drop(columns=['listed_url', 'cluster_id']), on='page_id', how='left', validate='many_to_one')
program['rural_indicator'] = boolean(program.rural)
program['safety_net_indicator'] = boolean(program.safety_net)
program['log_beds'] = np.log(num(program.beds).where(num(program.beds).gt(0)))
program['ownership_group'] = program.ownership.replace('', np.nan)
program['has_listed_url'] = program.page_id.ne('')
program['browser_measured'] = program.browser_measured.fillna(0)
program['listed_topology'] = np.where(program.path_or_query.eq(1), 'path_or_query', 'root_address')
program.loc[~program.has_listed_url, 'listed_topology'] = 'missing'
domain_map = w.set_index('origin_id').site_id
program['mapped_domain'] = program.domain_origin_id.map(domain_map).replace('', np.nan)
# A hostname is a subdomain syntactically; this does not establish dedicated ownership.
def subdomain(r):
    try:
        host = urlsplit(r['listed_url']).hostname or ''
        domain = r['mapped_domain']
        if not isinstance(domain, str) or not host:
            return np.nan
        return float(host.lower() not in [domain, 'www.' + domain] and host.lower().endswith('.' + domain))
    except ValueError:
        return np.nan
program['institutional_subdomain'] = program.apply(subdomain, axis=1)
program['tier_group'] = pd.Categorical(program.tier, categories=TIERS, ordered=False)
program['row_is_modeled_tier'] = program.tier.isin(TIERS)
REGIONS = {**dict.fromkeys('CT ME MA NH RI VT NJ NY PA'.split(), 'Northeast'),
           **dict.fromkeys('IN IL MI OH WI IA KS MN MO NE ND SD'.split(), 'Midwest'),
           **dict.fromkeys('DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX'.split(), 'South'),
           **dict.fromkeys('AZ CO ID MT NV NM UT WY AK CA HI OR WA'.split(), 'West')}
program['census_region'] = program.state.map(REGIONS).fillna('Territory or unknown')

# Vendor aliases are descriptive target links, not additional scanner observations.
valid = d[d.normalized_request_url.notna()].copy()
assert valid.normalized_request_url.nunique() == 1180
for col in ['lh_agentic', 'lh_accessibility', 'cf_content', 'cloudflare.scan_uuid']:
    assert valid.groupby('normalized_request_url')[col].nunique(dropna=True).max() <= 1
u = valid.sort_values('page_id').drop_duplicates('normalized_request_url').copy()

metrics = {'lh_agentic': 'Lighthouse agentic category (0–100)',
           'lh_accessibility': 'Lighthouse accessibility (0–100)',
           'cf_content': 'Cloudflare seven-check Content Site profile (0–100)',
           'initial_coverage': 'Same-navigation initial HTML token coverage (%)',
           'http_coverage': 'Separate HTTP rendered-token coverage (%)'}
summary_rows = []
for unit, frame in [('Listed URL', d), ('Normalized submitted URL', u), ('Program record', program)]:
    for key, label in metrics.items():
        s = describe(frame[key])
        ci = bootstrap(frame, [key], lambda a: np.median(a[:, 0])) if unit == 'Listed URL' else (None, None)
        summary_rows.append(dict(unit=unit, metric=label, frame_n=len(frame), missing_n=len(frame)-s['n'],
                                 **s, median_ci_low=ci[0], median_ci_high=ci[1],
                                 ci_method='2,000 cluster bootstrap replicates' if unit == 'Listed URL' else 'not calculated'))
save('score_summary.csv', summary_rows)
components = []
for key, label in {**feature_names, 'http_content_proxy': 'HTTP + text exposure proxy (not full functional endpoint)'}.items():
    for group, frame in [('All listed URLs', d), ('Listed path/query', d[d.path_or_query.eq(1)]),
                          ('Listed root', d[d.path_or_query.eq(0)])]:
        s = frame[key].dropna()
        components.append(dict(scope='page', stratum=group, measure=label, frame_n=len(frame),
                               positive_n=int(s.sum()), observed_n=len(s), missing_n=len(frame)-len(s),
                               rate=s.mean() if len(s) else None))
save('page_components.csv', components)

outcomes = []
for tool, col in [('HTTP', 'page.http.state'), ('Browser', 'page.browser.state'),
                  ('Lighthouse', 'lighthouse.state'), ('Cloudflare', 'cloudflare.state')]:
    for outcome, count in d[col].value_counts(dropna=False).items():
        outcomes.append(dict(tool=tool, outcome=outcome, n=int(count), frame_n=len(d), rate=count/len(d)))
save('collection_outcomes.csv', outcomes)

strata = []
for covariate in ['tier', 'coc_category', 'rural', 'safety_net', 'listed_topology', 'census_region', 'source']:
    for level, g in program.groupby(covariate, dropna=False, sort=True):
        for metric, label in {**metrics, 'browser_measured': 'Browser measurement success',
                              'http_content_proxy': 'HTTP + text exposure proxy'}.items():
            ds = describe(g[metric])
            strata.append(dict(covariate=covariate, level=level or 'missing', metric=label,
                               program_n=len(g), clusters=g.cluster_id.nunique(),
                               listed_urls=g.loc[g.page_id.ne(''), 'page_id'].nunique(), **ds))
save('program_strata.csv', strata)

# Returned check prevalence: only successful 2xx scan reports, one report per UUID.
checks = read(VENDOR / 'cloudflare_checks_long.csv')
checks = checks.merge(d[['page_id', 'normalized_request_url']], on='page_id', validate='many_to_one')
checks = checks[checks.source_state.eq('measured')].drop_duplicates(['scan_uuid', 'check_id'])
check_rows = []
for check, g in checks.groupby('check_id', sort=True):
    counts = g.status.value_counts().to_dict()
    known = g.status.isin(['pass', 'fail'])
    check_rows.append(dict(check_id=check, scope=g.scope.iloc[0], successful_reports=len(g),
                           pass_n=counts.get('pass', 0), fail_n=counts.get('fail', 0),
                           neutral_n=counts.get('neutral', 0), other_n=int((~g.status.isin(['pass','fail','neutral'])).sum()),
                           determinate_n=int(known.sum()),
                           pass_rate=counts.get('pass',0)/known.sum() if known.sum() else None,
                           source='Successful exact-URL reports; origin checks are report context'))
save('cloudflare_check_summary.csv', check_rows)
latest = read(VENDOR / 'cloudflare_origin_latest.csv')
origin_rows = []
for check, g in latest.groupby('check_id', sort=True):
    g = g[g.source_state.eq('measured')]
    k = g.status.isin(['pass', 'fail'])
    origin_rows.append(dict(check_id=check, scope=g.scope.iloc[0] if len(g) else None,
                            successful_origin_contexts=len(g), pass_n=int(g.status.eq('pass').sum()),
                            determinate_n=int(k.sum()), neutral_n=int(g.status.eq('neutral').sum()),
                            pass_rate=g.status.eq('pass').sum()/k.sum() if k.sum() else None))
save('cloudflare_origin_context.csv', origin_rows)

audits = read(VENDOR / 'lighthouse_audits_long.csv').merge(
    d[['page_id', 'normalized_request_url']], on='page_id', validate='many_to_one')
audits = audits[audits.normalized_request_url.notna()].drop_duplicates(['normalized_request_url', 'audit_id'])
audit_rows = []
for aid, g in audits.groupby('audit_id', sort=True):
    usable = g.applicable_measured_observation.eq('True')
    passed = boolean(g.loc[usable, 'passed_ge_0_9'])
    audit_rows.append(dict(audit_id=aid, scope=g.scope.iloc[0], reported_n=len(g), applicable_n=int(usable.sum()),
                           passed_n=int(passed.sum()), pass_rate=passed.mean() if len(passed) else None,
                           not_applicable_n=int(g.score_display_mode.eq('notApplicable').sum()),
                           error_n=int(g.score_display_mode.eq('error').sum())))
save('lighthouse_audit_results.csv', audit_rows)

correlations = []
for name, data in [('All waves', u), ('Both vendor reports current wave', u[u.lh_wave.eq('current') & u.cf_wave.eq('current')]),
                    ('Matching vendor final URL', u[u['lighthouse.final_url'].map(normalized).eq(u['cloudflare.final_url'].map(normalized))]),
                    ('No automated identity review flag', u[~u.identity_review_flag])]:
    for x, y in [('lh_agentic', 'lh_accessibility'), ('lh_agentic', 'cf_content'),
                 ('lh_accessibility', 'cf_content'), ('initial_coverage', 'lh_agentic')]:
        g = data.dropna(subset=[x, y])
        if len(g) < 5 or g[x].nunique()<2 or g[y].nunique()<2:
            continue
        rho = stats.spearmanr(g[x], g[y]).statistic
        ci = bootstrap(g, [x,y], lambda a: stats.spearmanr(a[:,0], a[:,1]).statistic)
        correlations.append(dict(analysis=name, x=metrics[x], y=metrics[y], n=len(g), clusters=g.cluster_id.nunique(),
                                  rho=rho, ci_low=ci[0], ci_high=ci[1],
                                  method='Spearman; cluster bootstrap percentile 95% CI; normalized submitted URLs'))
save('correlations.csv', correlations)

model_rows, model_inventory = [], []
base = 'C(tier_group, Treatment(reference="nci")) + rural_indicator + safety_net_indicator + path_or_query + institutional_subdomain'
specs = [('lh_agentic', 'OLS', 'lh_wave'), ('cf_content', 'OLS', 'cf_wave'),
         ('browser_measured', 'Binomial GLM', None), ('http_content_proxy', 'Binomial GLM', None)]
for outcome, family, wave in specs:
    for sensitivity in ['Adjusted', 'Add beds and ownership', 'Current wave only', 'Exclude identity review flags']:
        df = program[program.row_is_modeled_tier].copy()
        predictors = base
        needed = [outcome, 'rural_indicator', 'safety_net_indicator', 'path_or_query', 'institutional_subdomain']
        if wave:
            if sensitivity == 'Current wave only':
                df = df[df[wave].eq('current')]
            else:
                predictors += ' + C(' + wave + ')'
        elif sensitivity == 'Current wave only':
            continue  # Technical outcomes already consist of one current wave.
        if sensitivity == 'Add beds and ownership':
            predictors += ' + log_beds + C(ownership_group)'
            needed += ['log_beds', 'ownership_group']
        if sensitivity == 'Exclude identity review flags':
            df = df[~df.identity_review_flag.fillna(True)]
        complete = df.dropna(subset=needed).copy()
        formula = outcome + ' ~ ' + predictors
        entry = dict(outcome=outcome, model=family, analysis=sensitivity,
                     candidate_program_n=len(df), complete_case_n=len(complete),
                     excluded_n=len(df)-len(complete), clusters=complete.cluster_id.nunique(),
                     formula=formula, missing_by_variable={k:int(df[k].isna().sum()) for k in needed})
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                if family == 'OLS':
                    fit = smf.ols(formula, data=complete).fit(cov_type='cluster',
                              cov_kwds={'groups': complete.cluster_id, 'use_correction': True}, use_t=True)
                else:
                    fit = smf.glm(formula, data=complete, family=sm.families.Binomial()).fit(
                        cov_type='cluster', cov_kwds={'groups': complete.cluster_id, 'use_correction': True})
                entry['warnings'] = sorted(set(str(x.message) for x in caught))
            if np.linalg.matrix_rank(fit.model.exog) != fit.model.exog.shape[1]:
                raise ValueError('Rank-deficient model matrix')
            if family != 'OLS' and (not fit.converged or abs(fit.params).max()>15):
                raise ValueError('Logistic fit did not converge or suggests separation')
            ci = fit.conf_int()
            terms = [t for t in fit.params.index if t != 'Intercept']
            q = dict(zip(terms, multipletests(fit.pvalues.loc[terms], method='fdr_bh')[1]))
            for term in fit.params.index:
                beta, low, high = fit.params[term], ci.loc[term,0], ci.loc[term,1]
                logistic = family != 'OLS'
                model_rows.append(dict(outcome=outcome, analysis=sensitivity, model=family, term=term,
                                        estimate=np.exp(beta) if logistic else beta,
                                        ci_low=np.exp(low) if logistic else low,
                                        ci_high=np.exp(high) if logistic else high,
                                        estimate_unit='Odds ratio' if logistic else 'Score points (0–100)',
                                        p_value=fit.pvalues[term], q_value=q.get(term),
                                        program_n=len(complete), clusters=complete.cluster_id.nunique()))
            tier_idx = [i for i,t in enumerate(fit.params.index) if t.startswith('C(tier_group')]
            constraint = np.eye(len(fit.params))[tier_idx]
            joint = fit.wald_test(constraint, scalar=True)
            entry.update(status='estimated', joint_tier_p=float(joint.pvalue),
                         condition_number=float(np.linalg.cond(fit.model.exog)),
                         covariance='cluster robust by supplied health-system/domain cluster_id')
        except Exception as exc:
            entry.update(status='not estimated', error=str(exc))
        model_inventory.append(entry)
save('clustered_models.csv', model_rows)
jsave('model_inventory.json', model_inventory)

# Equal-domain summaries give one vote to each mapped registrable domain.
domain_means = program[program.mapped_domain.notna()].groupby('mapped_domain')[list(metrics)].mean()
save('equal_domain_scores.csv', domain_means.reset_index())
domain_summary = [dict(unit='Mapped registrable domain, mean of its linked program observations',
                       metric=metrics[k], **describe(domain_means[k])) for k in metrics]
save('equal_domain_summary.csv', domain_summary)

# Root versus listed-subpath comparison: historical policy context only.
origin_policy = read(PAGE / 'origin_policy.csv')
divergence = program[program.path_or_query.eq(1)].merge(origin_policy, on='domain_origin_id',
                                                       how='left', validate='many_to_one')
divergence_rows = []
for flag, label in [('origin_policy.robots_refuses_named_ai', 'Historical named-AI whole-site refusal'),
                     ('origin_policy.robots_refuses_star_only', 'Historical wildcard whole-site refusal')]:
    known = divergence['origin_policy.robots_determinate'].eq('True')
    good_page = divergence.initial_coverage.ge(50)
    values = boolean(divergence.loc[known & good_page, flag])
    divergence_rows.append(dict(context=label, subpath_program_n=len(divergence),
                                coverage_at_least_50_n=int(good_page.sum()),
                                determinate_historical_policy_n=int(values.notna().sum()),
                                positive_n=int(values.sum()), rate=values.mean(),
                                interpretation='Cross-wave program-weighted context; not exact landing-page bot permission'))
save('root_page_divergence.csv', divergence_rows)

# Existing Radar data are component-level context, not an identical-pipeline sector cohort.
radar = read(SOURCE / 'radar_benchmark.csv')
radar['pass_rate'] = num(radar.pass_rate)
radar_context = radar[radar.date.eq('2026-11-16') & radar.category.eq('top200k_all')].copy()
radar_context = radar_context.merge(pd.DataFrame(origin_rows)[['check_id','pass_rate','determinate_n']],
                                    on='check_id', how='left', suffixes=('_radar','_oncology_origin_context'))
radar_context['comparison_status'] = 'Descriptive historical context; different populations, dates and usable-scan denominators'
save('radar_context.csv', radar_context)

endpoint_status = [
    dict(endpoint='Proposed four-domain composite index', status='Not estimated', reason='Token ceiling, efficiency scaling and semantic scoring not fully specified. Existing vendor scores remain separate; neither is a validated clinical endpoint.'),
    dict(endpoint='Functional Agent Accessibility', status='Not estimable as specified', reason='No exact landing-page robot permission for the specified bot set. HTTP/text exposure proxy is reported separately. Multiset token coverage differs from raw text-length ratio.'),
    dict(endpoint='Accidental versus intentional AI blocking', status='Not estimable', reason='Intent and commercial-agent access cannot be inferred from study User-Agent failures. Historical policy refusals remain contextual observations.'),
    dict(endpoint='Domain versus landing-page divergence', status='Partial descriptive analysis', reason='Current listed-page content paired with historical origin policy. Listed pages are not manually verified cancer landing pages.'),
    dict(endpoint='Cross-sector readiness gap', status='Not estimable', reason='No identical-pipeline 50-site external benchmark cohort was collected. Archived Radar component rates are contextual only.'),
    dict(endpoint='Accessibility–agent readiness alignment', status='Estimated with measured-score substitution', reason='Official Lighthouse automated accessibility versus official agentic category and separate Cloudflare profile. No standalone axe pass-rate/critical-serious endpoint.'),
    dict(endpoint='Institutional and geographic associations', status='Exploratory clustered models', reason='Four existing study tiers, RUCA rurality, safety-net, address topology and collection wave. RUCA is not RUCC; safety-net is not SVI. No WAF/CMS covariate or ownership topology inference.'),
    dict(endpoint='Mutually exclusive four archetypes', status='Not assigned', reason='Proposed definitions overlap and are not exhaustive; WAF/bot permission and full semantics requirements unavailable. Assigning residuals would invent a classification rule.'),
    dict(endpoint='RUCC and SVI gradient', status='Not estimable', reason='No county/ZIP/FIPS linkage or SVI variables in supplied cohort. Available rural variable is tract RUCA 2020 codes 4–10.'),
    dict(endpoint='Random-intercept composite model', status='Not estimated', reason='Specified composite outcome unavailable. Cluster-robust OLS models of separate vendor scores retain cluster dependence without inventing a primary endpoint.'),
    dict(endpoint='Manual validation agreement', status='Not estimable', reason='No independently labeled 30-program manual validation sample; no kappa or validation accuracy claimed.'),
]
save('planned_endpoint_status.csv', endpoint_status)

selected = ['page_id','listed_url','normalized_request_url','cluster_id','mapped_domain','path_or_query',
            'browser_measured','http_measured','lh_agentic','lh_accessibility','cf_content',
            'initial_coverage','http_coverage','http_content_proxy','identity_review_flag','lh_wave','cf_wave',
            'page.http.state','page.browser.state','lighthouse.state','cloudflare.state',
            'page.started_utc','lighthouse.observation_time','cloudflare.observation_time',
            'lighthouse.final_url','cloudflare.final_url',*feature_names]
save('url_analysis_data.csv', d[selected])
program_columns = ['hospital_id','name','source','coc_category','tier','cluster_id','page_id','listed_url',
                   'mapped_domain','census_region','rural_indicator','safety_net_indicator','log_beds',
                   'ownership_group','path_or_query','institutional_subdomain','has_listed_url',
                   'browser_measured','lh_agentic','lh_accessibility','cf_content','initial_coverage',
                   'http_content_proxy','identity_review_flag','lh_wave','cf_wave']
save('program_analysis_data.csv', program[program_columns])

cohort = dict(program_records=len(program), coc_records=int(h.source.eq('coc').sum()),
              nci_only_records=int(h.source.eq('nci_only').sum()),
              modeled_tier_records=int(program.row_is_modeled_tier.sum()), listed_urls=len(d),
              program_records_with_listed_url=int(program.has_listed_url.sum()),
              program_records_without_listed_url=int((~program.has_listed_url).sum()),
              normalized_valid_urls=len(u), invalid_urls=int(d.url_eligible.eq('False').sum()),
              mapped_origins=len(origin_policy), mapped_registrable_domains=origin_policy.registrable_domain.nunique(),
              program_clusters=program.cluster_id.nunique(),
              tier_counts=program.tier.value_counts().to_dict(),
              source_kind_counts={t:d[t+'.source_kind'].value_counts().to_dict() for t in ['lighthouse','cloudflare']},
              collection_dates_utc={t:[d[col][d[col].ne('')].min(),d[col].max()] for t,col in
                                    [('technical','page.started_utc'),('lighthouse','lighthouse.observation_time'),('cloudflare','cloudflare.observation_time')]})
results = dict(generated_utc=datetime.now(timezone.utc).isoformat(), analysis_date_chicago='2026-11-28',
               random_seed=SEED, bootstrap_repetitions=B, cohort=cohort, score_summary=summary_rows,
               page_components=components, correlations=correlations, equal_domain_summary=domain_summary,
               endpoint_status=endpoint_status, model_inventory=model_inventory,
               software=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
                             scipy=scipy.__version__,statsmodels=statsmodels.__version__),
               analysis_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
jsave('results.json', results)
jsave('input_manifest.json', input_hashes)
shutil.copyfile(plan_path, OUT / 'supplied_study_plan.md')

# Deterministic numerical checks across independent source exports.
prior = json.loads((PAGE/'summary.json').read_text())
assert int(d.browser_measured.sum()) == prior['browser_states']['measured'] == 928
assert len(d) == sum(x['n'] for x in outcomes if x['tool']=='Lighthouse')
assert len(d) == sum(x['n'] for x in outcomes if x['tool']=='Cloudflare')
assert d.lh_agentic.notna().sum() == 925 and d.cf_content.notna().sum() == 620
assert program.loc[program.page_id.ne('')].page_id.isin(d.page_id).all()
assert not program.loc[~program.has_listed_url,['lh_agentic','cf_content']].notna().any().any()
for label,col,mode in feature_defs:
    expected = next((x for x in prior['headline_components'] if x['variable']==col),None)
    if expected:
        actual = next(x for x in components if x['stratum']=='All listed URLs' and x['measure']==label)
        assert actual['positive_n']==expected['n'] and actual['observed_n']==expected['denominator']
assert all(hashlib.sha256(Path(k).read_bytes()).hexdigest()==v for k,v in input_hashes.items())
jsave('verification.json', dict(input_hashes_unchanged=True, source_join_cardinality_checked=True,
                               scores_missing_on_failed_reports=True, aliases_excluded_from_vendor_inference=True,
                               component_counts_match_prior_verified_exports=True,
                               all_1374_program_records_retained=True, no_network_requests=True,
                               models_estimated=sum(x['status']=='estimated' for x in model_inventory),
                               models_not_estimated=sum(x['status']!='estimated' for x in model_inventory)))
print(json.dumps(tidy(dict(cohort=cohort, scores=summary_rows[:5],
                           correlations=correlations[:4],models=[{k:v for k,v in m.items() if k in
                           ['outcome','analysis','complete_case_n','clusters','status','error','joint_tier_p']} for m in model_inventory])),indent=2))
