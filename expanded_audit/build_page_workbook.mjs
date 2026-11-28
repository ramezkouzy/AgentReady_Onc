/** Reader-facing page results, exact-target links, and separate origin policy. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const run=path.resolve(process.argv[2]||'expanded_audit/runs/pages_full_v1');
const outputDir=path.resolve('outputs',path.basename(run));await fs.mkdir(outputDir,{recursive:true});
const s=JSON.parse(await fs.readFile(path.join(run,'summary.json'),'utf8'));
const input=JSON.parse(await fs.readFile(path.join(run,'workbook_inputs.json'),'utf8'));
const wb=Workbook.create();
const result=wb.worksheets.add('Results');
const pages=wb.worksheets.add('Listed pages');
const links=wb.worksheets.add('Program links');
const policy=wb.worksheets.add('Origin policy');
const header={fill:'#263D53',font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:34};
function setup(sh,range){sh.showGridLines=false;sh.getRange(range).format.font={name:'Arial',size:10,color:'#1E2D3B'};sh.getRange(range).format.verticalAlignment='center';}
setup(result,'A1:H40');result.getRange('A:A').format.columnWidth=58;result.getRange('B:D').format.columnWidth=13;
result.getRange('E:E').format.columnWidth=4;result.getRange('F:F').format.columnWidth=15;result.getRange('G:G').format.columnWidth=25;result.getRange('H:H').format.columnWidth=14;
result.getRange('A2').values=[['Individual listed-URL audit']];result.getRange('A2').format.font={name:'Arial',size:14,bold:true};
result.getRange('A3').values=[['Page measurements, origin policy and previous homepage results remain separate.']];
result.getRange('A5:B9').values=[['Listed URL targets',s.targets],['Completed target records',s.completed],['Program records with a listed URL',s.program_records_with_listed_url],['Program records without a listed URL',s.program_records_without_listed_url],['Targets with a listed path or query',s.targets_with_path_or_query]];
result.getRange('F5:H5').values=[['Client','Outcome','Targets']];result.getRange('F5:H5').format=header;
const states=['http','browser'].flatMap(c=>Object.entries(s[c+'_states']).map(([state,n])=>[c,state,n]));
result.getRange(`F6:H${5+states.length}`).values=states;result.getRange(`F6:H${5+states.length}`).format.rowHeight=25;
result.getRange('A12:D12').values=[['Page feature observed','Count','Eligible','Percent']];result.getRange('A12:D12').format=header;
result.getRange(`A13:D${12+s.headline_components.length}`).values=s.headline_components.map(r=>[r.measure,r.n,r.denominator,r.percent===null?null:r.percent/100]);
result.getRange('A13:A20').format.wrapText=true;result.getRange('A13:D20').format.rowHeight=30;result.getRange('D13:D20').setNumberFormat('0.0%');
result.getRange('A23:B27').values=[['Measured browser observations',s.browser_states.measured||0],['Distinct final document URLs',s.distinct_measured_browser_document_keys],['Listed targets in convergent destination groups',s.listed_targets_in_convergent_groups],['Nonroot requests ending at a root path',s.nonroot_targets_ending_at_root],['Median initial HTML coverage (eligible pairs)',s.same_navigation_text_coverage.median]];
result.getRange('B27').setNumberFormat('0.0%');
result.getRange('A30').values=[['Listed URLs are not verified cancer-program landing pages.']];
result.getRange('A32').values=[['Feature percentages exclude failed observations; absence is not inferred from failures.']];
result.getRange('A34').values=[['Prior Lighthouse/Cloudflare homepage scores are preserved only in homepage_reference.csv.']];
result.getRange('A36').values=[['Lighthouse/Cloudflare results are in separate vendor exports; existing exact-URL results are reused.']];
function fillTable(sh,rows,keys,labels,widths,tableName,title,source){
 const endCol=String.fromCharCode(64+keys.length);const endRow=rows.length+5;
 setup(sh,`A1:${endCol}${endRow}`);sh.getRange('A2').values=[[title]];sh.getRange('A2').format.font={name:'Arial',size:14,bold:true};
 sh.getRange('A3').values=[[source]];
 sh.getRange(`A5:${endCol}5`).values=[labels];sh.getRange(`A5:${endCol}5`).format=header;
 sh.getRange(`A6:${endCol}${endRow}`).values=rows.map(r=>keys.map(k=>{const v=r[k];return typeof v==='object'&&v!==null?JSON.stringify(v):v??null;}));
 sh.getRange(`A6:${endCol}${endRow}`).format.wrapText=true;sh.getRange(`A6:${endCol}${endRow}`).format.rowHeight=64;
 for(let i=0;i<keys.length;i++){const col=String.fromCharCode(65+i);sh.getRange(`${col}:${col}`).format.columnWidth=widths[i];}
 sh.tables.add(`A5:${endCol}${endRow}`,true,tableName).style='TableStyleLight1';sh.freezePanes.freezeRows(5);sh.freezePanes.freezeColumns(2);
}
const pkeys=['page_id','listed_url','page.browser.url','n_program_records','page.http.state','page.browser.state','page.rendered_main_tokens','page.initial_html_token_coverage','page.rendered_schema_any_format_present','page.rendered_medical_schema_object_count','page.rendered_medical_schema_name_telephone_address_count','page.rendered_unnamed_http_anchor_count','page.rendered_generic_named_http_anchor_count','page.rendered_canonical_valid_http_count','page.rendered_machine_date_iso_count','page.browser.nonroot_request_ended_at_root','page.browser.final_host_outside_mapped_domains'];
fillTable(pages,input.pages,pkeys,['Page ID','Original listed URL','Observed browser final URL','Program records','HTTP outcome','Browser outcome','Rendered text tokens','Initial HTML token coverage','Any schema.org','Medical JSON-LD objects','Medical objects with name/phone/address','Unnamed HTTP links','Generic HTTP link names','Valid canonical count','Parseable date count','Nonroot ended at root','Outside mapped domains'],[28,120,120,16,23,23,19,22,18,22,28,20,23,22,21,23,25],'ListedPageResults','Each exact listed URL retains its own observation','Source: new passive page scan; complete fields and definitions in page_metrics.csv and page_data_dictionary.csv.');
pages.getRange(`H6:H${input.pages.length+5}`).setNumberFormat('0.0%');
pages.getRange(`E6:F${input.pages.length+5}`).format.horizontalAlignment='center';
fillTable(links,input.program_links,['hospital_id','name','listed_url','page_id','domain_origin_id','mapped_homepage','cluster_id','tier','state','rural','safety_net','ccn'],['Program ID','Hospital / program name','Listed URL','Page ID','Separate origin ID','Mapped homepage','Original cluster ID','Tier','State','Rural','Safety net','CMS CCN'],[22,65,120,28,25,65,22,27,12,17,17,18],'ProgramPageLinks','Every program links to its exact listed URL and separate origin','Source: corrected_dataset/hospitals.csv, linked by exact trimmed listed_url; all 1,374 records retained.');
fillTable(policy,input.origin_policy,['domain_origin_id','mapped_origin','registrable_domain','origin_policy.robots_determinate','origin_policy.robots_refuses_named_ai','origin_policy.robots_refuses_star_only','origin_policy.robots_refuses_training_only','origin_policy.robots_source','origin_policy.cf_scan_time_utc'],['Origin ID','Mapped origin','Registrable domain','Robots determinate','Named AI whole-site refusal','Wildcard whole-site refusal','Training-only refusal','Robots evidence source','Historical scan UTC'],[25,65,45,22,29,29,25,48,34],'OriginPolicyContext','Historical origin policy; separate from page outcomes','Source: corrected_dataset/websites.csv; whole-site robot rules do not establish path-specific access or current policy.');
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'Results!A5:D20',include:'values',tableMaxRows:16,tableMaxCols:4,maxChars:2000})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:1000})).ndjson);
for(const [sheetName,range,label] of [['Results','A1:H38','results'],['Listed pages','A2:F9','pages'],['Program links','A2:F9','links'],['Origin policy','A2:F9','policy']]){
 const im=await wb.render({sheetName,range,format:'png',scale:1});await fs.writeFile(path.join(outputDir,label+'_preview.png'),new Uint8Array(await im.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(path.join(outputDir,'program_page_audit.xlsx'));
console.log('Saved '+path.join(outputDir,'program_page_audit.xlsx'));
