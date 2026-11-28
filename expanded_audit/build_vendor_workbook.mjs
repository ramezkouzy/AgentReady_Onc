/** Reader-facing exact-URL vendor results; complete evidence stays in CSV/raw. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const out=path.resolve('outputs/page_vendor_results');
const data=JSON.parse(await fs.readFile(path.join(out,'workbook_inputs.json'),'utf8'));
const {pages,summary,dictionary,audit_summary,cloudflare_checks:checks}=data;
const wb=Workbook.create();
const result=wb.worksheets.add('Results'),observations=wb.worksheets.add('URL observations'),cf=wb.worksheets.add('Cloudflare checks'),lh=wb.worksheets.add('Lighthouse audits'),dict=wb.worksheets.add('Dictionary');
const header={fill:'#263D53',font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},verticalAlignment:'center',wrapText:true,rowHeight:40};
const col=i=>{let s='';for(i++;i;i=Math.floor((i-1)/26))s=String.fromCharCode(65+(i-1)%26)+s;return s;};
function base(sh,range){sh.showGridLines=false;sh.getRange(range).format.font={name:'Arial',size:10,color:'#1E2D3B'};sh.getRange(range).format.verticalAlignment='center';}
function table(sh,rows,fields,labels,widths,name,title,source){
 const end=col(fields.length-1),last=5+rows.length;base(sh,`A1:${end}${last}`);
 sh.getRange('A2').values=[[title]];sh.getRange('A2').format.font={name:'Arial',size:14,bold:true};sh.getRange('A3').values=[[source]];
 sh.getRange(`A5:${end}5`).values=[labels];sh.getRange(`A5:${end}5`).format=header;
 sh.getRange(`A6:${end}${last}`).values=rows.map(r=>fields.map(k=>typeof r[k]==='object'&&r[k]!==null?JSON.stringify(r[k]):r[k]??null));
 sh.getRange(`A6:${end}${last}`).format.wrapText=true;sh.getRange(`A6:${end}${last}`).format.rowHeight=52;
 widths.forEach((w,i)=>{sh.getRange(`${col(i)}:${col(i)}`).format.columnWidth=w;});
 sh.tables.add(`A5:${end}${last}`,true,name).style='TableStyleLight1';sh.freezePanes.freezeRows(5);sh.freezePanes.freezeColumns(2);
}
base(result,'A1:H40');result.getRange('A:A').format.columnWidth=24;result.getRange('B:B').format.columnWidth=42;result.getRange('C:C').format.columnWidth=17;result.getRange('D:D').format.columnWidth=4;result.getRange('E:E').format.columnWidth=19;result.getRange('F:F').format.columnWidth=34;result.getRange('G:G').format.columnWidth=17;result.getRange('H:H').format.columnWidth=5;
result.getRange('A2').values=[['Lighthouse and Cloudflare | exact-URL results']];result.getRange('A2').format.font={name:'Arial',size:14,bold:true};
result.getRange('A3').values=[['Existing results are reused; new requests cover only missing normalized submitted URLs.']];
result.getRange('A5:C5').values=[['Tool','Observation source','Listed targets']];result.getRange('A5:C5').format=header;
const sourceRows=['lighthouse','cloudflare'].flatMap(t=>Object.entries(summary[t].source_kinds).map(([kind,n])=>[t,kind,n]));
result.getRange(`A6:C${5+sourceRows.length}`).values=sourceRows;result.getRange(`A6:C${5+sourceRows.length}`).format.rowHeight=24;result.getRange(`C6:C${5+sourceRows.length}`).setNumberFormat('#,##0');
result.getRange('E5:G5').values=[['Tool','Observation outcome','Listed targets']];result.getRange('E5:G5').format=header;
const stateRows=['lighthouse','cloudflare'].flatMap(t=>Object.entries(summary[t].states).map(([state,n])=>[t,state,n]));
result.getRange(`E6:G${5+stateRows.length}`).values=stateRows;result.getRange(`E6:G${5+stateRows.length}`).format.rowHeight=24;result.getRange(`G6:G${5+stateRows.length}`).setNumberFormat('#,##0');
result.getRange('A24:C26').values=[['Frame','Distinct listed URL strings',summary.targets],['Lighthouse','Distinct selected source files',summary.lighthouse.distinct_selected_source_files],['Cloudflare','Distinct selected source files',summary.cloudflare.distinct_selected_source_files]];
result.getRange('C24:C26').setNumberFormat('#,##0');
for(const [r,text] of [[29,'Multiple listed spellings may share one exact submitted-URL report; they are not independent observations.'],[31,'Historical and new waves retain collection dates. Failed observations have missing scores.'],[33,'The seven-check Cloudflare Content Site profile combines page and origin/domain conventions.'],[35,'Cloudflare checks show returned report evidence; origin checks are summarized separately in the CSV exports.'],[37,'Lighthouse CLS is a single run; it is separate from the earlier median over repeated runs.']])result.getRange(`A${r}`).values=[[text]];
const observationFields=['page_id','listed_url','lighthouse.state','lighthouse.accessibility_score','lighthouse.agentic_category_score','lighthouse.single_run_cls','cloudflare.state','cloudflare.content_site_seven_check_score','lighthouse.source_kind','lighthouse.observation_time','cloudflare.source_kind','cloudflare.observation_time','cloudflare.scan_uuid','cloudflare.report_url'];
const excelDate=s=>s?(Date.parse(s)-Date.UTC(1899,11,30))/86400000:null;
const display=pages.map(p=>({...p,'lighthouse.observation_time':excelDate(p['lighthouse.observation_time']),'cloudflare.observation_time':excelDate(p['cloudflare.observation_time'])}));
table(observations,display,observationFields,['Page ID','Original listed URL','Lighthouse outcome','Accessibility score','Agentic category score','Single-run CLS','Cloudflare outcome','Content Site seven-check score (mixed scope)','Lighthouse source','Lighthouse UTC','Cloudflare source','Cloudflare UTC','Cloudflare scan UUID','Cloudflare report link'],[27,100,31,20,22,19,34,31,32,26,32,26,43,85],'VendorObservations','One row per listed URL; equivalent submitted addresses share a report','Source: page_vendor_metrics.csv and vendor_source_provenance.csv; raw hashes, final URLs, errors and scanner metadata remain in the complete CSV.');
observations.getRange(`D6:E${pages.length+5}`).setNumberFormat('0.0%');observations.getRange(`F6:F${pages.length+5}`).setNumberFormat('0.000');observations.getRange(`H6:H${pages.length+5}`).setNumberFormat('0');for(const c of ['J','L'])observations.getRange(`${c}6:${c}${pages.length+5}`).setNumberFormat('mm/dd/yy hh:mm');
observations.getRange(`F6:F${pages.length+5}`).format.horizontalAlignment='center';
for(const c of ['J','L'])observations.getRange(`${c}6:${c}${pages.length+5}`).format.horizontalAlignment='center';
const checkIds=[...new Set(checks.map(r=>r.check_id))].sort(),scope=new Map(checks.map(r=>[r.check_id,r.scope])),byPage=new Map();
for(const r of checks){if(!byPage.has(r.page_id))byPage.set(r.page_id,{});byPage.get(r.page_id)[r.check_id]=r.status??null;}
const cfRows=pages.map(p=>({page_id:p.page_id,listed_url:p.listed_url,outcome:p['cloudflare.state'],...byPage.get(p.page_id)}));
table(cf,cfRows,['page_id','listed_url','outcome',...checkIds],['Page ID','Original listed URL','Scan outcome',...checkIds.map(c=>c+' ('+(scope.get(c)==='origin_or_domain'?'origin':scope.get(c)==='page_document'?'page':'mixed')+')')],[27,100,34,...checkIds.map(()=>25)],'CloudflareReturnedChecks','Checks returned by each exact submitted-URL report','Source: cloudflare_checks_long.csv; request URLs and messages retained there. Origin/domain checks repeat report context; blank is not a failed criterion.');
table(lh,audit_summary,['audit_id','scope','reported_observations','applicable_measured_n','passed_n','description'],['Lighthouse audit','Scope','Reported listed targets','Applicable measured targets','Targets with score ≥0.9','Criterion description from Lighthouse'],[55,29,25,28,27,150],'LighthouseAuditSummary','All returned Lighthouse audits remain visible','Source: lighthouse_audits_long.csv and lighthouse_audit_summary.csv; counts are descriptive by listed target, with equivalent addresses sharing an observation.');
lh.getRange(`A6:F${audit_summary.length+5}`).format.rowHeight=80;
lh.getRange(`C6:E${audit_summary.length+5}`).setNumberFormat('#,##0');
lh.getRange(`C6:E${audit_summary.length+5}`).format.horizontalAlignment='center';
table(dict,dictionary,['field','definition'],['Field in page_vendor_metrics.csv','Definition'],[62,150],'VendorDictionary','Vendor field definitions','Source: vendor_data_dictionary.csv; table-level scope definitions are in vendor_table_dictionary.csv.');dict.getRange(`A6:B${dictionary.length+5}`).format.rowHeight=70;
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'Results!A5:C18',include:'values',tableMaxRows:14,tableMaxCols:3,maxChars:2000})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:1000})).ndjson);
for(const [sheetName,range,label] of [['Results','A1:H39','results'],['URL observations','A2:H9','observations'],['URL observations','I2:N9','sources'],['Cloudflare checks','A2:F9','checks'],['Lighthouse audits','A2:F9','audits'],['Dictionary','A2:B10','dictionary']]){
 if(process.argv.includes('--render-only')&&process.argv[process.argv.indexOf('--render-only')+1]!==label)continue;
 const im=await wb.render({sheetName,range,format:'png',scale:1});await fs.writeFile(path.join(out,label+'_preview.png'),new Uint8Array(await im.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(out,'lighthouse_cloudflare_results.xlsx'));
console.log('Saved Lighthouse/Cloudflare workbook');
