/** Resumable Cloudflare URL Scanner v2 submissions. Never exports credentials. */
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import dns from 'node:dns';
import {targetUrl,rateKeys} from './target.mjs';
dns.setDefaultResultOrder('ipv4first');
const args=process.argv.slice(2),opt=(key,fallback)=>args.includes(key)?args[args.indexOf(key)+1]:fallback;
const out=path.resolve(opt('--out','expanded_audit/runs/cloudflare_pages_full_v1'));
const credentials=JSON.parse(await fs.readFile(path.resolve(opt('--credentials','expanded_audit/config/cloudflare_credentials.json')),'utf8'));
if(!/^[a-f0-9]{32}$/i.test(credentials.account_id)||!credentials.api_token)throw Error('Invalid Cloudflare credential configuration');
const api='https://api.cloudflare.com/client/v4/accounts/'+credentials.account_id+'/urlscanner/v2';
const framePath=path.resolve(opt('--frame','expanded_audit/config/pages/frame.json'));
const all=JSON.parse(await fs.readFile(framePath,'utf8'));let frame=all;
const referenceFramePath=path.resolve(opt('--reference-frame','expanded_audit/config/pages/frame.json'));
const referenceFrame=JSON.parse(await fs.readFile(referenceFramePath,'utf8'));
const reusedLighthousePath=opt('--reused-lighthouse',null);
const reusedLighthouse=new Set(reusedLighthousePath?JSON.parse(await fs.readFile(path.resolve(reusedLighthousePath),'utf8')):[]);
const adoptFrom=opt('--adopt-from',null);
if(args.includes('--ids')){const ids=new Set(JSON.parse(await fs.readFile(opt('--ids'),'utf8')));frame=all.filter(p=>ids.has(p.page_id));}
if(args.includes('--limit'))frame=frame.slice(0,Number(opt('--limit')));
const passive=path.resolve(opt('--passive','expanded_audit/runs/pages_full_v2'));
const lighthouseRun=path.resolve(opt('--lighthouse','expanded_audit/runs/lighthouse_pages_full_v1'));
const pm=JSON.parse(await fs.readFile(path.join(passive,'manifest.json'),'utf8'));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const visibility=opt('--visibility','Unlisted');if(!['Unlisted','Public'].includes(visibility))throw Error('Invalid visibility');
const protocol={version:'1.0.3',unit:'Distinct listed URL; full path/query submitted',agentReadiness:true,country:null,country_control:'Account does not permit geo selection; record actual scanner country',visibility,
 customagent:pm.user_agent.replace(/AgentReadyOncologyResearch\/\S+/,'AgentReadyOncologyResearch/1.2.0-Cloudflare'),
 content_site_profile:['robotsTxt','sitemap','linkHeaders','markdownNegotiation','robotsTxtAiRules','contentSignals','dnsAid'],
 keep_all_checks:true,server_commerce_classification:'Recorded, not overwritten; Content Site subset fixed in analysis',
 submit_interval_ms:10500,request_interval_ms:1000,batch_size:Math.max(1,Math.min(100,Number(opt('--batch-size',100)))),
 poll_after_submission_ms:30000,max_result_queries_per_iteration:2,result_query_order:'least_recently_polled_first',wait_for_passive_domain_completion:true,wait_for_lighthouse_domain_completion:true,
 per_domain_submission_policy:'At most one pending scan per requested hostname and mapped domain; batches contain distinct rate-limit keys',attempts:1};
const codeHash=sha(await fs.readFile(new URL('./cloudflare.mjs',import.meta.url),'utf8')+await fs.readFile(new URL('./target.mjs',import.meta.url),'utf8'));
const fingerprint=sha(codeHash+JSON.stringify(protocol));
for(const d of ['sites','submissions','raw','code'])await fs.mkdir(path.join(out,d),{recursive:true});
let previous;try{previous=JSON.parse(await fs.readFile(path.join(out,'manifest.json'),'utf8'));}catch{}
if(previous&&previous.fingerprint!==fingerprint)throw Error('Different Cloudflare code/protocol: choose a new run directory');
const manifest={...(previous||{}),schema:'aro.cloudflare.pages/1',fingerprint,code_sha256:codeHash,frame_sha256:sha(await fs.readFile(framePath)),protocol,targets:frame.length,started_utc:previous?.started_utc||new Date().toISOString(),passive_run:passive,lighthouse_run:lighthouseRun,adopted_submission_source:adoptFrom?path.resolve(adoptFrom):previous?.adopted_submission_source||null};
await fs.writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));await fs.copyFile(framePath,path.join(out,'frame.json'));
for(const name of ['cloudflare.mjs','target.mjs'])await fs.copyFile(new URL('./'+name,import.meta.url),path.join(out,'code',name));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let lastRequest=0,lastSubmit=0;
function redact(value){return JSON.parse(JSON.stringify(value).replaceAll(credentials.api_token,'<redacted-token>').replaceAll(credentials.account_id,'<redacted-account>'));}
async function call(endpoint,method='GET',body){
 const delta=Date.now()-lastRequest;if(delta<protocol.request_interval_ms)await sleep(protocol.request_interval_ms-delta);
 lastRequest=Date.now();
 const r=await fetch(api+endpoint,{method,headers:{Authorization:'Bearer '+credentials.api_token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(45000)});
 let payload;const raw=await r.text();try{payload=JSON.parse(raw);}catch{payload={unparsed:raw.slice(0,600)};}
 return {status:r.status,payload:payload.result&&typeof payload.result==='object'?payload.result:payload,retry_after:r.headers.get('retry-after'),error_codes:(payload.errors||[]).map(e=>({code:e.code??e.status,message:e.message??e.detail??e.title}))};
}
const dependencies=new Map();for(const p of referenceFrame)for(const key of rateKeys(p)){if(!dependencies.has(key))dependencies.set(key,new Set());dependencies.get(key).add(p.page_id);}
const exists=async p=>{try{await fs.access(p);return true;}catch{return false;}};
if(adoptFrom){
 const source=path.resolve(adoptFrom),prior=JSON.parse(await fs.readFile(path.join(source,'manifest.json'),'utf8'));
 for(const key of ['agentReadiness','country','visibility','customagent'])if(prior.protocol[key]!==protocol[key])throw Error('Cannot adopt submissions with different scan options: '+key);
 const byId=new Map(frame.map(p=>[p.page_id,p]));
 for(const name of await fs.readdir(path.join(source,'submissions'))){
   if(!/^p-.*\.json$/.test(name))continue;
   const sub=JSON.parse(await fs.readFile(path.join(source,'submissions',name),'utf8')),p=byId.get(sub.page_id);
   if(!p)continue;
   if(sub.submitted_url!==targetUrl(p))throw Error('Adopted submission URL mismatch');
   const dst=path.join(out,'submissions',name);if(await exists(dst))continue;
   await fs.writeFile(dst,JSON.stringify({...sub,fingerprint,submitted_by_fingerprint:sub.fingerprint,adopted_from:path.join(source,'submissions',name)},null,2));
 }
 for(const name of await fs.readdir(path.join(source,'sites'))){
   if(!/^p-.*\.json$/.test(name))continue;
   const priorRecord=JSON.parse(await fs.readFile(path.join(source,'sites',name),'utf8')),p=byId.get(priorRecord.page_id);
   if(!p)continue;
   if(priorRecord.requested_url!==p.target_url)throw Error('Adopted completed URL mismatch');
   const dst=path.join(out,'sites',name);if(await exists(dst))continue;
   if(priorRecord.raw_result){
     const data=await fs.readFile(path.join(source,priorRecord.raw_result.path));
     await fs.writeFile(path.join(out,priorRecord.raw_result.path),data);
   }
   await fs.writeFile(dst,JSON.stringify({...priorRecord,fingerprint,collected_by_fingerprint:priorRecord.fingerprint,adopted_from:path.join(source,'sites',name)},null,2));
 }
 // A definitive API URL-validation rejection is an observed outcome, not an
 // ambiguous submission. Preserve it and do not try that same URL again.
 for(const name of await fs.readdir(path.join(source,'submissions'))){
   if(!name.endsWith('.rejected.json'))continue;
   const checkpoint=JSON.parse(await fs.readFile(path.join(source,'submissions',name),'utf8'));
   const responsePath=path.join(source,'submissions',name.replace('.rejected.','.response.'));
   if(!(await exists(responsePath)))continue;
   const response=JSON.parse(await fs.readFile(responsePath,'utf8'));
   const invalidUrl=[400,422].includes(response.status)&&response.error_codes?.some(e=>e.code==='validationerror'&&/url is invalid/i.test(e.message));
   if(!invalidUrl&&response.status<500)continue;
   for(const id of checkpoint.page_ids){
     const p=byId.get(id);if(!p||await exists(path.join(out,'sites',id+'.json')))continue;
     await saveRecord(p,{state:invalidUrl?'api_url_rejected':'api_submission_uncertain',api_status:response.status,api_errors:response.error_codes,finished_utc:checkpoint.started_utc,adopted_from:responsePath});
   }
 }
}
async function saveRecord(p,record){const dst=path.join(out,'sites',p.page_id+'.json');await fs.writeFile(dst+'.tmp',JSON.stringify(redact({schema:'aro.cloudflare.page/1',fingerprint,page_id:p.page_id,listed_url:p.listed_url,requested_url:p.target_url,...record}),null,2));await fs.rename(dst+'.tmp',dst);}
let complete=0;const pending=new Map(),unsubmitted=new Map();
for(const p of frame){
 const saved=path.join(out,'sites',p.page_id+'.json');if(await exists(saved)){const r=JSON.parse(await fs.readFile(saved,'utf8'));if(r.fingerprint!==fingerprint)throw Error('Mixed page records');complete++;continue;}
 if(!p.url_eligible){await saveRecord(p,{state:'invalid_url',error:p.url_issue,finished_utc:new Date().toISOString()});complete++;continue;}
 const sp=path.join(out,'submissions',p.page_id+'.json');
 if(await exists(sp)){const sub=JSON.parse(await fs.readFile(sp,'utf8'));if(sub.fingerprint!==fingerprint)throw Error('Mixed submissions');pending.set(p.page_id,{p,sub});}
 else unsubmitted.set(p.page_id,p);
}
let stopped=false;
while((unsubmitted.size||pending.size)&&!stopped){
 const passiveDone=new Set((await fs.readdir(path.join(passive,'sites'))).filter(f=>f.endsWith('.json')).map(f=>f.slice(0,-5)));
 const lighthouseDone=new Set((await fs.readdir(path.join(lighthouseRun,'sites'))).filter(f=>f.endsWith('.json')).map(f=>f.slice(0,-5)));
 for(const id of reusedLighthouse)lighthouseDone.add(id);
 const pendingKeys=new Set([...pending.values()].flatMap(({p})=>rateKeys(p)));
 const ready=[...unsubmitted.values()].filter(p=>rateKeys(p).every(k=>!pendingKeys.has(k)&&[...(dependencies.get(k)||[])].every(id=>passiveDone.has(id)&&lighthouseDone.has(id))));
 if(ready.length&&Date.now()-lastSubmit>=protocol.submit_interval_ms){
   const occupied=new Set([...pending.values()].flatMap(({p})=>rateKeys(p))),batch=[];
   for(const p of ready){const keys=rateKeys(p);if(keys.some(k=>occupied.has(k)))continue;batch.push(p);keys.forEach(k=>occupied.add(k));if(batch.length>=protocol.batch_size)break;}
   const requestBody=batch.map(p=>({url:targetUrl(p),agentReadiness:true,visibility,customagent:protocol.customagent}));
   // A checkpoint prevents automatic re-submission after an ambiguous network
   // failure: scan creation is not assumed idempotent.
   const batchId=sha(batch.map(p=>p.page_id).join('|')).slice(0,20);
   const inflight=path.join(out,'submissions','batch-'+batchId+'.inflight.json');
   if(await exists(inflight))throw Error('Ambiguous prior submission; reconcile batch '+batchId+' before retrying');
   await fs.writeFile(inflight,JSON.stringify({page_ids:batch.map(p=>p.page_id),requested_urls:requestBody.map(p=>p.url),started_utc:new Date().toISOString()}));
   let response;
   try{response=await call(batch.length===1?'/scan':'/bulk','POST',batch.length===1?requestBody[0]:requestBody);}catch(e){
     const code=e.cause?.code||e.name;
     if(['UND_ERR_CONNECT_TIMEOUT','ECONNREFUSED','ENOTFOUND','EAI_AGAIN','ENETUNREACH'].includes(code)){
       await fs.rename(inflight,inflight.replace('.inflight.','.connection_failed.'));lastSubmit=Date.now();
       console.log(JSON.stringify({submission_connection_error:code,batch_id:batchId,action:'connection_never_established_retry_after_delay'}));await sleep(15000);continue;
     }
     console.log(JSON.stringify({submission_connection_error:code,batch_id:batchId,action:'stopped_without_resubmission'}));throw Error('Submission status unknown; see inflight checkpoint');
   }
   lastSubmit=Date.now();
   await fs.writeFile(path.join(out,'submissions','batch-'+batchId+'.response.json'),JSON.stringify(redact(response),null,2));
   if(response.status===429){await fs.unlink(inflight);console.log(JSON.stringify({api_rate_limited:true,submission_batch:batch.length}));await sleep(Math.min(60000,Math.max(10000,Number(response.retry_after||30)*1000)));continue;}
   if(batch.length===1&&[400,422].includes(response.status)&&response.error_codes?.some(e=>e.code==='validationerror'&&/url is invalid/i.test(e.message))){
     await fs.rename(inflight,inflight.replace('.inflight.','.rejected.'));
     const p=batch[0];await saveRecord(p,{state:'api_url_rejected',api_status:response.status,api_errors:response.error_codes,finished_utc:new Date().toISOString()});
     unsubmitted.delete(p.page_id);complete++;console.log(JSON.stringify({complete,total:frame.length,page_id:p.page_id,state:'api_url_rejected'}));continue;
   }
   if(batch.length===1&&response.status>=500){
     await fs.rename(inflight,inflight.replace('.inflight.','.rejected.'));
     const p=batch[0];await saveRecord(p,{state:'api_submission_uncertain',api_status:response.status,api_errors:response.error_codes,finished_utc:new Date().toISOString()});
     unsubmitted.delete(p.page_id);complete++;console.log(JSON.stringify({complete,total:frame.length,page_id:p.page_id,state:'api_submission_uncertain',action:'no_automatic_POST_retry'}));continue;
   }
   if(response.status<200||response.status>=300){await fs.rename(inflight,inflight.replace('.inflight.','.rejected.'));await fs.writeFile(path.join(out,'api_blocker.json'),JSON.stringify(redact(response),null,2));console.log(JSON.stringify({api_submission_rejected:response.status,errors:response.error_codes,details:redact(response.payload)}));stopped=true;break;}
   const results=Array.isArray(response.payload)?response.payload:[response.payload];
   if(results.length!==batch.length||results.some(x=>!x.uuid)){console.log(JSON.stringify({unexpected_submission_shape:true,batch_id:batchId,action:'stopped_for_reconciliation'}));throw Error('Unexpected submission shape; no automatic retry');}
   const canonicalKey=url=>{const u=new URL(url);u.hash='';return u.href;};
   const byUrl=new Map();for(const item of results){const key=canonicalKey(item.url);if(!byUrl.has(key))byUrl.set(key,[]);byUrl.get(key).push(item);}
   const matched=requestBody.map(b=>byUrl.get(canonicalKey(b.url))?.shift());
   if(matched.some(x=>!x))throw Error('Submission URLs could not be reconciled; inspect saved response before any retry');
   for(let i=0;i<batch.length;i++){
     const p=batch[i],res=matched[i];
     const sub={fingerprint,page_id:p.page_id,submitted_url:requestBody[i].url,canonical_submitted_url:res.url,uuid:res.uuid,visibility:res.visibility,submitted_utc:new Date().toISOString(),submission_response:redact(res)};
     await fs.writeFile(path.join(out,'submissions',p.page_id+'.json'),JSON.stringify(sub,null,2));pending.set(p.page_id,{p,sub});unsubmitted.delete(p.page_id);
   }
   await fs.rename(inflight,inflight.replace('.inflight.','.complete.'));
   console.log(JSON.stringify({submitted:batch.length,pending:pending.size,unsubmitted:unsubmitted.size,complete}));
 }
 let polls=0;
 for(const [id,{p,sub}] of [...pending].sort((a,b)=>(a[1].sub.last_polled_ms||0)-(b[1].sub.last_polled_ms||0))){
   if(Date.now()-Date.parse(sub.submitted_utc)<protocol.poll_after_submission_ms)continue;
   if(sub.last_polled_ms&&Date.now()-sub.last_polled_ms<10000)continue;
   if(polls++>=protocol.max_result_queries_per_iteration)break;
   sub.last_polled_ms=Date.now();
   let response;try{response=await call('/result/'+encodeURIComponent(sub.uuid));}catch(e){console.log(JSON.stringify({result_connection_error:e.cause?.code||e.name,page_id:id,action:'safe_GET_retry_later'}));await sleep(10000);break;}
   if(response.status===429){await sleep(Math.min(60000,Math.max(10500,Number(response.retry_after||15)*1000)));break;}
   if([404,202].includes(response.status))continue;
   if(response.status>=500){console.log(JSON.stringify({api_result_temporary_error:response.status,page_id:id}));await sleep(10000);break;}
   if(response.status<200||response.status>=300){console.log(JSON.stringify({api_result_rejected:response.status,page_id:id,errors:response.error_codes}));await fs.writeFile(path.join(out,'api_blocker.json'),JSON.stringify(redact(response),null,2));stopped=true;break;}
   const raw=response.payload;
   if(!raw.task&&!raw.page){console.log(JSON.stringify({unexpected_result_shape:true,page_id:id}));continue;}
   if(raw.task?.status&&['queued','pending','running'].includes(raw.task.status.toLowerCase()))continue;
   const data=Buffer.from(JSON.stringify(redact(raw)));const filename=p.page_id+'.json.gz';await fs.writeFile(path.join(out,'raw',filename),zlib.gzipSync(data));
   const agent=raw.meta?.processors?.agentReadiness||raw.agentReadiness;
   let taskUrlMatches=null;try{const a=new URL(raw.task?.url),b=new URL(sub.submitted_url);a.hash='';b.hash='';taskUrlMatches=a.href===b.href;}catch{}
   const record={state:agent?'completed_with_checks':'completed_without_checks',scan_uuid:sub.uuid,submitted_utc:sub.submitted_utc,finished_utc:new Date().toISOString(),
     canonical_submitted_url:sub.canonical_submitted_url,task:raw.task,page:raw.page,scanner:raw.scanner,agent_readiness:agent||null,
     task_url_matches_submission:taskUrlMatches,
     raw_result:{path:'raw/'+filename,sha256:sha(data),bytes:data.length},visibility:raw.task?.visibility||sub.visibility};
   await saveRecord(p,record);pending.delete(id);complete++;
   console.log(JSON.stringify({complete,total:frame.length,page_id:id,state:record.state,task_success:raw.task?.success,status:raw.page?.status}));
 }
 if(unsubmitted.size||pending.size)await sleep(2000);
}
manifest.finished_utc=new Date().toISOString();manifest.completed=complete;manifest.unsubmitted=unsubmitted.size;manifest.pending=pending.size;manifest.api_blocked=stopped;
await fs.writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));
console.log(JSON.stringify({complete,targets:frame.length,unsubmitted:unsubmitted.size,pending:pending.size,api_blocked:stopped}));
