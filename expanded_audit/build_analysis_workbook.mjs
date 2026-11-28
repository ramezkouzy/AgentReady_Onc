/** Native results workbook. Statistical estimates are imported from verified offline outputs. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const out=path.resolve(process.env.ARO_ANALYSIS_OUT??'outputs/analysis_2026_11_28');
const d=JSON.parse(await fs.readFile(path.join(out,'workbook_inputs.json'),'utf8'));
const wb=Workbook.create();
const names=[...(d.recovery?['Recovery overview','Unresolved variables','Component provenance']:[]),...(d.composite?['Composite results','Composite URL scores','Composite models','Composite rules']:[]),'Results','Institutional strata','Check results','Correlations','Models','Methods and endpoints','URL data'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
const col=i=>{let s='';for(i++;i;i=Math.floor((i-1)/26))s=String.fromCharCode(65+(i-1)%26)+s;return s;};
const hdr={fill:'#263D53',font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:40};
function title(sh,text,scope,last='J',rows=100){
 sh.showGridLines=false;sh.getRange(`A1:${last}${rows}`).format.font={name:'Arial',size:10,color:'#1E2D3B'};
 sh.getRange(`A1:${last}${rows}`).format.verticalAlignment='center';
 sh.getRange('A2').values=[[text]];sh.getRange('A2').format.font={name:'Arial',size:14,bold:true};
 sh.getRange('A3').values=[[scope]];sh.getRange('A3').format.font.italic=true;
}
function table(sh,rows,fields,labels,widths,id,row=5,height=32){
 const end=col(fields.length-1),last=row+rows.length;
 sh.getRange(`A${row}:${end}${row}`).values=[labels];sh.getRange(`A${row}:${end}${row}`).format=hdr;
 if(rows.length){sh.getRange(`A${row+1}:${end}${last}`).values=rows.map(r=>fields.map(k=>r[k]??null));
 sh.getRange(`A${row+1}:${end}${last}`).format.wrapText=true;sh.getRange(`A${row+1}:${end}${last}`).format.rowHeight=height;}
 widths.forEach((w,i)=>sh.getRange(`${col(i)}:${col(i)}`).format.columnWidth=w);
 sh.tables.add(`A${row}:${end}${last}`,true,id).style='TableStyleLight1';
 return last;
}
const result=sheets.Results;result.tabColor='#263D53';
title(result,'Updated CoC/NCI website analysis',d.recovery?'Frozen baseline vendor/component measures. Supplemental composite collection is documented in Recovery overview.':'November 28, 2026. Separate scores and measured components. No new website requests.','H',40);
const headline=d.scores.map(x=>({metric:x.metric,n:x.n,missing:x.missing_n,median:x.median,q1:x.q1,q3:x.q3,lo:x.median_ci_low,hi:x.median_ci_high}));
table(result,headline,['metric','n','missing','median','q1','q3','lo','hi'],['Measure','Observed URLs','Missing URLs','Median','Q1','Q3','Median CI low','Median CI high'],[66,18,18,16,16,16,20,20],'ScoreSummary');
result.getRange('B6:C10').setNumberFormat('#,##0');result.getRange('D6:H10').setNumberFormat('0.0');result.getRange('A6:H10').format.rowHeight=44;
const c=d.cohort;
table(result,[{measure:'All program records',n:c.program_records},{measure:'CoC records',n:c.coc_records},{measure:'Additional NCI-only records',n:c.nci_only_records},{measure:'Exact listed URL strings',n:c.listed_urls},{measure:'Normalized valid submitted addresses',n:c.normalized_valid_urls},{measure:'Four comparison-tier records',n:c.modeled_tier_records},{measure:'Supplied website/domain clusters',n:c.program_clusters}],['measure','n'],['Cohort unit','Records'],[66,18],'CohortSummary',14,27);
result.getRange('B15:B21').setNumberFormat('#,##0');
for(const [r,text] of [[24,'Scores summarize different algorithms and usable-result samples; their numeric differences are not calibrated gaps.'],[26,'Vendor correlations remove equivalent submitted-address aliases. Hospital-level model errors cluster on shared website/domain IDs.'],[28,'Missing scores and failed scans remain unavailable. Current technical pages and historical origin policies retain their distinct dates.'],[30,d.composite?'The four-domain composite and operationalized functional endpoint are added in the Composite tabs. SVI/RUCC and cross-sector data remain unavailable.':'The proposed composite, exact functional endpoint, SVI/RUCC models and 50-site cross-sector comparison are not estimated.'],[32,'Statistical estimates are imported from the offline analysis; changing this workbook does not refit models or bootstrap intervals.']])result.getRange(`A${r}`).values=[[text]];

const inst=sheets['Institutional strata'];title(inst,'Program-weighted institutional descriptions','Shared URL scores are inherited. These rows are descriptive; clustered inference is in Models.','J',d.strata.length+6);
table(inst,d.strata,['covariate','level','metric','program_n','n','clusters','median','q1','q3','mean'],['Stratum','Level','Measure','Program frame','Observed programs','Clusters in stratum','Median','Q1','Q3','Mean'],[20,24,70,19,20,22,16,16,16,16],'InstitutionalStrata',5,42);
inst.getRange(`D6:F${d.strata.length+5}`).setNumberFormat('#,##0');inst.getRange(`G6:J${d.strata.length+5}`).setNumberFormat('0.0');
inst.freezePanes.freezeRows(5);inst.freezePanes.freezeColumns(2);

const check=sheets['Check results'];
const allChecks=[...d.components.map(x=>({tool:'Page extractor',check:x.measure,scope:'page',n:x.observed_n,positive:x.positive_n,rate:x.rate,unavailable:x.missing_n})),
 ...d.cloudflare.map(x=>({tool:'Cloudflare',check:x.check_id,scope:x.scope,n:x.determinate_n,positive:x.pass_n,rate:x.pass_rate,neutral:x.neutral_n,unavailable:x.other_n})),
 ...d.lighthouse.map(x=>({tool:'Lighthouse',check:x.audit_id,scope:x.scope,n:x.applicable_n,positive:x.passed_n,rate:x.pass_rate,neutral:x.not_applicable_n,unavailable:x.error_n}))];
title(check,'Page components and individual vendor checks','Each row has its own denominator. Cloudflare: unique successful UUIDs. Lighthouse: unique submitted addresses.','H',allChecks.length+6);
table(check,allChecks,['tool','check','scope','n','positive','rate','neutral','unavailable'],['Tool','Component / check','Scope','Observed applicable','Positive / passed','Positive share','Neutral / not applicable','Unavailable / errors'],[22,67,27,22,21,20,26,26],'ComponentResults',5,42);
check.getRange(`D6:E${allChecks.length+5}`).setNumberFormat('#,##0');check.getRange(`F6:F${allChecks.length+5}`).setNumberFormat('0.0%');check.getRange(`G6:H${allChecks.length+5}`).setNumberFormat('#,##0');
check.freezePanes.freezeRows(5);check.freezePanes.freezeColumns(2);

const corr=sheets.Correlations;title(corr,'Rank correlations and sensitivity analyses','Spearman rho; 2,000 cluster-bootstrap replicates; percentile 95% intervals; seed 20261128.','H',d.correlations.length+6);
table(corr,d.correlations,['analysis','x','y','n','clusters','rho','ci_low','ci_high'],['Analysis','Measure 1','Measure 2','Unique addresses','Clusters','Spearman rho','CI low','CI high'],[45,66,70,22,18,20,19,19],'Correlations',5,52);
corr.getRange(`D6:E${d.correlations.length+5}`).setNumberFormat('#,##0');corr.getRange(`F6:H${d.correlations.length+5}`).setNumberFormat('0.000');corr.freezePanes.freezeRows(5);corr.freezePanes.freezeColumns(1);

const model=sheets.Models;title(model,'Clustered multivariable models and sensitivities','Complete cases in four tiers. NCI reference. OLS differences in score points; binomial GLM estimates are odds ratios.','L',d.models.length+6);
table(model,d.models,['outcome','analysis','term','estimate_unit','estimate','ci_low','ci_high','p_value','q_value','program_n','clusters','model'],['Outcome','Analysis','Predictor','Estimate unit','Estimate','CI low','CI high','p value','BH q value','Programs','Clusters','Model'],[26,36,66,25,18,18,18,18,18,18,18,24],'ClusteredModels',5,42);
model.getRange(`E6:G${d.models.length+5}`).setNumberFormat('0.000');model.getRange(`H6:I${d.models.length+5}`).setNumberFormat('[<0.001]"<0.001";0.000');model.getRange(`J6:K${d.models.length+5}`).setNumberFormat('#,##0');model.getRange(`K6:K${d.models.length+5}`).format.horizontalAlignment='center';model.freezePanes.freezeRows(5);model.freezePanes.freezeColumns(3);
model.getRange('N5:T5').values=[['Outcome','Analysis','Candidate programs','Complete cases','Clusters','Joint tier p','Excluded']];model.getRange('N5:T5').format=hdr;
model.getRange(`N6:T${d.model_samples.length+5}`).values=d.model_samples.map(x=>[x.outcome,x.analysis,x.candidate_program_n,x.complete_case_n,x.clusters,x.joint_tier_p,x.excluded_n]);
model.getRange(`N6:T${d.model_samples.length+5}`).format={font:{name:'Arial',size:10,color:'#1E2D3B'},verticalAlignment:'center',wrapText:true,rowHeight:42};
[28,40,22,20,18,20,18].forEach((w,i)=>model.getRange(`${col(i+13)}:${col(i+13)}`).format.columnWidth=w);
model.getRange(`S6:S${d.model_samples.length+5}`).setNumberFormat('[<0.001]"<0.001";0.000');model.tables.add(`N5:T${d.model_samples.length+5}`,true,'ModelSamples').style='TableStyleLight1';

const method=sheets['Methods and endpoints'];title(method,'Planned endpoints and analysis methods','Source: supplied study plan; completed page/vendor exports; corrected dataset codebook. Input hashes are in the package.','C',50);
table(method,d.endpoint_status,['endpoint','status','reason'],['Planned endpoint','Analysis status','Definition / reason'],[48,43,140],'EndpointCoverage',5,90);
const mr=20;
table(method,d.methods.map((text,i)=>({item:'Method '+(i+1),detail:text})),['item','spacer','detail'],['Method','Scope','Description'],[48,43,140],'AnalysisMethodsFinal',mr,100);
method.freezePanes.freezeRows(5);

const data=sheets['URL data'];title(data,'Processed listed-URL analysis records','Sources: page_metrics.csv and page_vendor_metrics.csv, joined 1:1 by page_id. Detailed program records remain in the CSV package.','Q',d.urls.length+6);
table(data,d.urls,['page_id','listed_url','cluster_id','path_or_query','lh_agentic','lh_accessibility','cf_content','initial_coverage','http_coverage','http_content_proxy','identity_review_flag','lh_wave','cf_wave','page.http.state','page.browser.state','lighthouse.state','cloudflare.state'],['Page ID','Original listed URL','Cluster ID','Path / query','LH agentic (0–100)','LH accessibility (0–100)','CF profile (0–100)','Initial HTML token coverage (%)','HTTP token coverage (%)','HTTP + content proxy (0/1)','Identity review flag','LH wave','CF wave','HTTP outcome','Browser outcome','LH outcome','CF outcome'],[28,95,24,18,25,28,25,31,28,31,26,24,24,30,30,32,40],'URLAnalysisData',5,42);
data.getRange(`E6:I${d.urls.length+5}`).setNumberFormat('0.0');data.getRange(`D6:D${d.urls.length+5}`).setNumberFormat('0');data.getRange(`J6:J${d.urls.length+5}`).setNumberFormat('0');data.freezePanes.freezeRows(5);data.freezePanes.freezeColumns(2);

if(d.composite){
 const c=d.composite,cr=sheets['Composite results'];cr.tabColor='#263D53';
 title(cr,'Four-domain aggregate composite analysis','Exploratory operationalization. Four domains x 25 points. Unknown measurements are not zero.','H',46);
 table(cr,c.summary,['metric','n','missing_n','median','q1','q3','median_ci_low','median_ci_high'],['Composite / domain','Observed URLs','Unavailable','Median','Q1','Q3','Median CI low','Median CI high'],[64,20,20,18,18,18,20,20],'CompositeSummary',5,44);
 cr.getRange('B6:C11').setNumberFormat('#,##0');cr.getRange('D6:H11').setNumberFormat('0.0');
 table(cr,c.functional,['unit','endpoint','observed_n','pass_n','unknown_n','pass_rate'],['Unit','Functional endpoint','Determinate','Passed','Unknown','Pass share'],[64,45,20,18,18,20],'FunctionalEndpoints',15,44);
 // Restore widths shared with the summary table.
 [64,45,20,18,18,20,20,20].forEach((w,i)=>cr.getRange(`${col(i)}:${col(i)}`).format.columnWidth=w);
 cr.getRange('C16:E19').setNumberFormat('#,##0');cr.getRange('F16:F19').setNumberFormat('0.0%');
 table(cr,c.archetypes,['archetype','listed_url_n'],['Exclusive classification with explicit residuals','Listed URLs'],[64,45],'CompositeArchetypes',23,35);
 for(const [r,text] of [[34,'Strict composite: all 100 possible points observed. Complete-case subset; no national extrapolation.'],[36,'Coverage-qualified sensitivity: each domain has >=20/25 possible points observed, then each is prorated to 25.'],[38,'Domain medians use different complete-domain samples and should not be added.'],[40,'Functional endpoint combines archived declared bot policies, study-User-Agent access and content exposure.'],[42,'Archetypes add precedence and preserve unknown/uncovered cases; WAF intent is not inferred.'],[44,'Vendor scores remain in their original tabs. Composite rules document every scoring assumption.']])cr.getRange(`A${r}`).values=[[text]];
 const cu=sheets['Composite URL scores'];
 title(cu,'Composite scorecard for all 1,204 listed URLs','Strict score requires 100 observed points. Lower/upper values are missing-data bounds, not confidence intervals.','O',c.urls.length+6);
 table(cu,c.urls,['page_id','listed_url','strict_composite','coverage_qualified_composite','observed_points','lower_bound','upper_bound','access_governance_score','machine_delivery_score','semantic_js_score','protocols_trust_score','functional_accessibility','policy_class','archetype','effective_origin'],['Page ID','Original listed URL','Strict composite (0–100)','Coverage-qualified sensitivity (0–100)','Observed possible points','Score lower bound','Score upper bound','Access / governance (0–25)','Machine delivery (0–25)','Semantic / JS (0–25)','Protocols / trust (0–25)','Functional endpoint (0/1)','Robots policy class','Exclusive archetype / residual','Observed origin'],[28,88,28,33,25,23,23,30,28,28,30,28,36,68,70],'CompositeURLScores',5,44);
 cu.getRange(`C6:K${c.urls.length+5}`).setNumberFormat('0.0');cu.getRange(`L6:L${c.urls.length+5}`).setNumberFormat('0');cu.freezePanes.freezeRows(5);cu.freezePanes.freezeColumns(2);
 const cm=sheets['Composite models'];
 title(cm,'Composite models, alignment and scoring sensitivity','MixedLM: random domain intercept. Other models cluster by supplied website/domain ID. Complete cases; exploratory estimates.','K',140);
 table(cm,c.models,['outcome','model','term','unit','estimate','ci_low','ci_high','p_value','q_value','program_n','clusters'],['Outcome','Model','Predictor','Estimate unit','Estimate','CI low','CI high','p value','BH q value','Programs','Clusters / domains'],[38,30,63,24,24,24,24,24,24,24,24],'CompositeModelEstimates',5,44);
 cm.getRange(`E6:G${c.models.length+5}`).setNumberFormat('0.000');cm.getRange(`H6:I${c.models.length+5}`).setNumberFormat('[<0.001]"<0.001";0.000');cm.getRange(`J6:K${c.models.length+5}`).setNumberFormat('#,##0');
 const ar=9+c.models.length;
 table(cm,c.correlations,['x','y','n','clusters','rho','ci_low','ci_high'],['Score 1','Score 2','Unique addresses','Clusters','Spearman rho','CI low','CI high'],[38,30,63,24,24,24,24],'CompositeCorrelations',ar,52);
 cm.getRange(`E${ar+1}:G${ar+c.correlations.length}`).setNumberFormat('0.000');
 const sr=ar+c.correlations.length+4;
 table(cm,c.sensitivities,['analysis','n','median','q1','q3','mean_change_vs_strict','max_absolute_change'],['Scoring sensitivity','URLs','Median','Q1','Q3','Mean change','Max absolute change'],[38,30,63,24,24,24,24],'CompositeSensitivities',sr,44);
 cm.getRange(`C${sr+1}:G${sr+c.sensitivities.length}`).setNumberFormat('0.0');
 // One consistent column plan for the three vertically stacked tables.
 [45,60,68,24,22,24,24,24,24,24,24].forEach((w,i)=>cm.getRange(`${col(i)}:${col(i)}`).format.columnWidth=w);
 cm.freezePanes.freezeRows(5);cm.freezePanes.freezeColumns(2);
 const rules=sheets['Composite rules'];
 title(rules,'Composite scoring rules and measurement coverage','Source: supplied study-plan variable dictionary, archived page/vendor evidence, composite_scoring_spec.json. Rules were finalized after collection.','F',70);
 table(rules,c.component_coverage,['component','domain','max_points','observed_n','unavailable_n','definition'],['Component','Domain','Maximum points','Observed URLs','Unavailable','Operational rule / assumption'],[36,43,23,22,22,145],'CompositeRules',5,80);
 rules.getRange('E6:E20').format.horizontalAlignment='center';
 for(const [r,text] of [[24,'Strict score: sum all 15 observed weighted components. Every domain contributes exactly 25 possible points.'],[26,'Qualified sensitivity: require >=20/25 observed points per domain, then prorate each domain to 25.'],[28,'Missing checks stay unavailable. Score bounds add zero or the full possible points for unknown components; they are not confidence intervals.'],[30,'Root-resource observations and current page measurements span different collection waves. Resource origins must align.'],[32,'Semantic labels are structural proxies. Token ceiling and scaling were specified after collection. No readiness threshold or clinical validation is claimed.'],[34,'Full composite methods, random-intercept diagnostics and technical references are in analysis_report.html and composite_scoring_spec.json.']])rules.getRange(`A${r}`).values=[[text]];
 rules.freezePanes.freezeRows(5);
}

if(d.recovery){
 const r=d.recovery,overview=sheets['Recovery overview'];overview.tabColor='#3776A1';
 title(overview,'Composite recovery: coverage, provenance and assumptions','Frozen baseline + deterministic saved archives + targeted missing-variable study-client wave. No Lighthouse/Cloudflare rescan.','I',105);
 table(overview,r.stages,['analysis','observed_urls','missing_urls','median','q1','q3','median_ci_low','median_ci_high'],['Evidence / sensitivity sample','Complete URLs','Unavailable URLs','Median','Q1','Q3','Median CI low','Median CI high'],[65,20,22,18,18,18,22,22],'RecoveryStages',5,48);
 overview.getRange(`D6:H${r.stages.length+5}`).setNumberFormat('0.00');
 table(overview,r.coverage,['component','weight','baseline_observed','archive_observed','final_observed','remaining_unknown','direct_observed_cells','coding_corrections'],['Component','Weight','Baseline observed','Archive observed','Final observed','Still unknown','Direct-client cells','Coding corrections'],[65,20,22,18,18,18,22,22],'RecoveryCoverage',16,36);
 table(overview,r.measurement_sensitivities,['analysis','paired_urls','median','q1','q3','changed_scores','max_absolute_change','spearman_with_primary'],['Measurement sensitivity','Same paired URLs','Median','Q1','Q3','Changed scores','Max point change','Rank correlation'],[65,20,22,18,18,18,22,22],'RecoveryMeasurement',35,44);
 overview.getRange(`C36:E${r.measurement_sensitivities.length+35}`).setNumberFormat('0.00');
 r.rules.forEach((text,i)=>{overview.getRange(`A${43+i*3}:H${45+i*3}`).merge();overview.getRange(`A${43+i*3}`).values=[[text]];overview.getRange(`A${43+i*3}:H${45+i*3}`).format.wrapText=true;});
 overview.freezePanes.freezeRows(5);
 const missing=sheets['Unresolved variables'];missing.tabColor='#C0783B';
 title(missing,'Unresolved component cells','Every remaining unknown has a retained reason and evidence path. Denial or transport failure is not absence.','G',r.unresolved.length+6);
 table(missing,r.unresolved,['page_id','listed_url','component','state','reason','source_files_json','details_json'],['Page ID','Listed address','Component','Residual state','Reason','Evidence paths','Status / error details'],[28,78,30,38,76,110,95],'UnresolvedCells',5,46);
 missing.freezePanes.freezeRows(5);missing.freezePanes.freezeColumns(2);
 const provenance=sheets['Component provenance'];
 title(provenance,'Component-level evidence ledger','18,060 cells: baseline value, retained/recovered value, evidence source mode, timestamp and SHA-256.','L',r.provenance.length+6);
 table(provenance,r.provenance,['page_id','component','weight','baseline_value','value','state','stage','source_mode','validation_reason','last_observed_utc','source_files_json','source_sha256_json'],['Page ID','Component','Weight','Baseline value','Final value','Cell state','Evidence stage','Source mode','Decision / validation','Last evidence UTC','Evidence files','SHA-256 values'],[28,30,14,20,20,27,35,39,70,35,120,100],'CellProvenance',5,40);
 provenance.getRange(`D6:E${r.provenance.length+5}`).setNumberFormat('0.000');
 provenance.freezePanes.freezeRows(5);provenance.freezePanes.freezeColumns(2);
}

wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'Results!A5:H10',include:'values',tableMaxRows:6,tableMaxCols:8,maxChars:2500})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:1000})).ndjson);
const previews=[...(d.recovery?[['Recovery overview','A1:H13','recovery'],['Unresolved variables','A2:G9','unresolved']]:[]),...(d.composite?[['Composite results','A1:H11','composite_results'],['Composite results','A15:F19','composite_functional'],['Composite URL scores','A2:H10','composite_urls'],['Composite models','A2:K10','composite_models'],['Composite rules','A2:F9','composite_rules']]:[]),['Results','A1:H21','results'],['Institutional strata','A2:J10','strata'],['Check results','A2:H10','checks'],['Correlations','A2:H9','correlations'],['Models','A2:L10','models'],['Models','N5:T12','model_samples'],['Methods and endpoints','A2:C9','methods'],['Methods and endpoints','A20:C24','methods_detail'],['URL data','A2:G10','url_data']];
for(const [sheetName,range,label] of previews){if(process.argv.includes('--render-only')&&!process.argv[process.argv.indexOf('--render-only')+1].split(',').includes(label))continue;const im=await wb.render({sheetName,range,format:'png',scale:1});await fs.writeFile(path.join(out,label+'_preview.png'),new Uint8Array(await im.arrayBuffer()));}
await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(out,'updated_analysis.xlsx'));
console.log('Saved updated_analysis.xlsx');
