/** Recover accepted reports after server errors using GET only; never POST. */
import fs from 'node:fs/promises';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import dns from 'node:dns';
dns.setDefaultResultOrder('ipv4first');
const args=process.argv.slice(2),option=(k,v)=>args.includes(k)?args[args.indexOf(k)+1]:v;
const run=path.resolve(option('--run','expanded_audit/runs/cloudflare_pages_delta_v6'));
const credentials=JSON.parse(await fs.readFile('expanded_audit/config/cloudflare_credentials.json','utf8'));
const manifest=JSON.parse(await fs.readFile(path.join(run,'manifest.json'),'utf8'));
if(args.includes('--apply')&&!manifest.finished_utc)throw Error('Wait until the scan scheduler has finished before changing records');
const api='https://api.cloudflare.com/client/v4/accounts/'+credentials.account_id+'/urlscanner/v2';
const redact=x=>JSON.parse(JSON.stringify(x).replaceAll(credentials.api_token,'<redacted-token>').replaceAll(credentials.account_id,'<redacted-account>'));
const key=url=>{const u=new URL(url);u.hash='';return u.href;};
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function get(endpoint){
 const r=await fetch(api+endpoint,{headers:{Authorization:'Bearer '+credentials.api_token},signal:AbortSignal.timeout(45000)});
 const body=await r.json();if(!r.ok)throw Error('Read-only reconciliation request returned '+r.status+' '+JSON.stringify(redact(body.errors||[])));
 return redact(body.result&&typeof body.result==='object'?body.result:body);
}
const uncertain=[];
for(const name of await fs.readdir(path.join(run,'sites'))){
 if(!name.endsWith('.json'))continue;
 const r=JSON.parse(await fs.readFile(path.join(run,'sites',name),'utf8'));
 if(r.state==='api_submission_uncertain')uncertain.push(r);
}
if(!uncertain.length){console.log(JSON.stringify({uncertain:0}));process.exit(0);}
// Search within the requested hostname using the documented page.domain field.
// Exact submitted URL and the start-time window are independently checked below.
const found=new Map(),queries=[],hosts=new Set();
for(const record of uncertain){
 hosts.add(new URL(record.requested_url).hostname);
 // Domain search indexes the final page hostname. Locate candidates through
 // observed redirects, then still require the complete submitted URL and time.
 try{
  const page=JSON.parse(await fs.readFile(path.join(manifest.passive_run,'sites',record.page_id+'.json'),'utf8'));
  for(const url of [page.browser?.url,page.http?.url])if(url)hosts.add(new URL(url).hostname);
 }catch{}
}
for(const host of hosts){
 const query='apikey:me AND page.domain:'+host;queries.push(query);
 const search=await get('/search?'+new URLSearchParams({q:query,size:'100'}));
 if(!Array.isArray(search.results))throw Error('Unexpected search shape; no records changed');
 if(search.results.length>=100)throw Error('Search result cap reached; narrow the time window before applying');
 for(const r of search.results)found.set(r.task?.uuid||r._id,r);
 await pause(1100);
}
const result=[...found.values()];
const directory=path.join(run,'reconciliation');await fs.mkdir(directory,{recursive:true});
await fs.writeFile(path.join(directory,'search.json'),JSON.stringify({queried_utc:new Date().toISOString(),queries,results:result},null,2));
let recovered=0,unmatched=0,ambiguous=0;
for(const record of uncertain){
 const matches=result.filter(r=>{
  try{return key(r.task?.url)===key(record.requested_url)&&Math.abs(Date.parse(r.task.time)-Date.parse(record.finished_utc))<=120000;}catch{return false;}
 });
 if(!matches.length){unmatched++;continue;}
 if(matches.length!==1){ambiguous++;continue;}
 if(!args.includes('--apply')){recovered++;continue;}
 const match=matches[0],uuid=match.task.uuid;await pause(1100);
 const raw=await get('/result/'+encodeURIComponent(uuid));
 if(!raw.task||!raw.page||['queued','pending','running'].includes((raw.task.status||'').toLowerCase()))continue;
 if(key(raw.task.url)!==key(record.requested_url))throw Error('Recovered report request mismatch');
 const data=Buffer.from(JSON.stringify(raw)),filename=record.page_id+'.json.gz';
 await fs.writeFile(path.join(run,'raw',filename),zlib.gzipSync(data));
 await fs.writeFile(path.join(directory,record.page_id+'.previous_record.json'),JSON.stringify(record,null,2));
 const agent=raw.meta?.processors?.agentReadiness||raw.agentReadiness;
 await fs.writeFile(path.join(run,'submissions',record.page_id+'.json'),JSON.stringify({fingerprint:record.fingerprint,page_id:record.page_id,submitted_url:record.requested_url,canonical_submitted_url:raw.task.url,uuid,visibility:raw.task.visibility,submitted_utc:raw.task.time,recovered_from_read_only_search:true},null,2));
 const repaired={...record,api_attempt_utc:record.api_attempt_utc||record.finished_utc,state:agent?'completed_with_checks':'completed_without_checks',scan_uuid:uuid,submitted_utc:raw.task.time,
  canonical_submitted_url:raw.task.url,finished_utc:new Date().toISOString(),task:raw.task,page:raw.page,scanner:raw.scanner,
  agent_readiness:agent||null,task_url_matches_submission:true,raw_result:{path:'raw/'+filename,sha256:sha(data),bytes:data.length},
  visibility:raw.task.visibility,recovered_after_api_server_error:true,recovery_method:'Read-only API search, exact submitted URL and ±120 second start-time window'};
 await fs.writeFile(path.join(run,'sites',record.page_id+'.json'),JSON.stringify(repaired,null,2));recovered++;
}
const summary={queried_utc:new Date().toISOString(),uncertain:uncertain.length,search_results:result.length,exact_url_and_time_matches:recovered,unmatched,ambiguous,applied:args.includes('--apply'),no_new_scan_submissions:true};
await fs.writeFile(path.join(directory,'summary.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary));
