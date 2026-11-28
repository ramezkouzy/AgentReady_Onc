import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import {targetUrl,rateKeys} from '../target.mjs';
const args=process.argv.slice(2),opt=(key,fallback)=>args.includes(key)?args[args.indexOf(key)+1]:fallback;
const out=path.resolve(opt('--out','expanded_audit/runs/lighthouse_pages_full_v1'));
const passive=path.resolve(opt('--passive','expanded_audit/runs/pages_full_v2'));
const framePath=path.resolve(opt('--frame','expanded_audit/config/pages/frame.json'));
const all=JSON.parse(await fs.readFile(framePath,'utf8'));
const referenceFramePath=path.resolve(opt('--reference-frame','expanded_audit/config/pages/frame.json'));
const referenceFrame=JSON.parse(await fs.readFile(referenceFramePath,'utf8'));
let frame=all;
if(args.includes('--ids')){const ids=new Set(JSON.parse(await fs.readFile(opt('--ids'),'utf8')));frame=all.filter(p=>ids.has(p.page_id));}
if(args.includes('--limit'))frame=frame.slice(0,Number(opt('--limit')));
const sha=v=>crypto.createHash('sha256').update(v).digest('hex');
const settings={onlyCategories:['agentic-browsing','accessibility'],formFactor:'desktop',locale:'en-US',
 maxWaitForFcp:30000,maxWaitForLoad:45000,pauseAfterFcpMs:1000,pauseAfterLoadMs:1000,networkQuietThresholdMs:1000,cpuQuietThresholdMs:1000,
 throttlingMethod:'simulate',throttling:{rttMs:40,throughputKbps:10240,requestLatencyMs:0,downloadThroughputKbps:0,uploadThroughputKbps:0,cpuSlowdownMultiplier:1},
 screenEmulation:{mobile:false,width:1350,height:940,deviceScaleFactor:1,disabled:false},disableStorageReset:false,disableFullPageScreenshot:false};
const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const passiveManifest=JSON.parse(await fs.readFile(path.join(passive,'manifest.json'),'utf8'));
const userAgent=passiveManifest.user_agent.replace(/AgentReadyOncologyResearch\/\S+/,'AgentReadyOncologyResearch/1.2.0-Lighthouse');
const files=['collect.mjs','child.mjs','package.json','package-lock.json'];
const codeHash=sha((await Promise.all(files.map(f=>fs.readFile(new URL('./'+f,import.meta.url),'utf8')))).join('')+await fs.readFile(new URL('../target.mjs',import.meta.url),'utf8'));
const protocol={version:'1.0.0',unit:'Distinct listed URL',lighthouse:'13.6.0',chrome:passiveManifest.chrome,
 concurrency:Number(opt('--concurrency',4)),per_navigation_wall_timeout_ms:150000,settings,user_agent:userAgent,
 rate_policy:'Wait for every passive target sharing requested hostname or mapped domain to finish; then serialize Lighthouse within those keys with a two-second gap',
 attempts:1,no_successful_only_filter:true,raw_audits_retained:true,derived_fraction:'Not combined with prior homepage pass fraction; single-run CLS, raw per-audit results and built-in categories retained separately'};
const fingerprint=sha(codeHash+JSON.stringify(protocol));
await fs.mkdir(path.join(out,'sites'),{recursive:true});await fs.mkdir(path.join(out,'reports'),{recursive:true});await fs.mkdir(path.join(out,'code'),{recursive:true});
let previous;try{previous=JSON.parse(await fs.readFile(path.join(out,'manifest.json'),'utf8'));}catch{}
if(previous&&previous.fingerprint!==fingerprint)throw Error('Run fingerprint changed; use a new directory');
const manifest={...(previous||{}),schema:'aro.lighthouse.pages/1',started_utc:previous?.started_utc||new Date().toISOString(),fingerprint,code_sha256:codeHash,frame_sha256:sha(await fs.readFile(framePath)),targets:frame.length,protocol,passive_run:passive};
await fs.writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));await fs.copyFile(framePath,path.join(out,'frame.json'));
for(const f of files)await fs.copyFile(new URL('./'+f,import.meta.url),path.join(out,'code',f));await fs.copyFile(new URL('../target.mjs',import.meta.url),path.join(out,'code','target.mjs'));
const dependencies=new Map();
for(const p of referenceFrame)for(const key of rateKeys(p)){if(!dependencies.has(key))dependencies.set(key,new Set());dependencies.get(key).add(p.page_id);}
const exists=async p=>{try{await fs.access(p);return true;}catch{return false;}};
const done=new Set();for(const name of await fs.readdir(path.join(out,'sites'))){if(!name.endsWith('.json'))continue;const r=JSON.parse(await fs.readFile(path.join(out,'sites',name),'utf8'));if(r.fingerprint!==fingerprint)throw Error('Mixed records');done.add(r.page_id);}
const pending=new Map(frame.filter(p=>!done.has(p.page_id)).map(p=>[p.page_id,p]));
const activeKeys=new Set(),finishedKeys=new Map();let active=0;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function saveInvalid(p){const now=new Date().toISOString();const r={schema:'aro.lighthouse.page/1',page_id:p.page_id,listed_url:p.listed_url,requested_url:p.target_url,fingerprint,state:'invalid_url',error:p.url_issue,started_utc:now,finished_utc:now,duration_ms:0,audits:[]};await fs.writeFile(path.join(out,'sites',p.page_id+'.json'),JSON.stringify(r,null,2));done.add(p.page_id);}
async function run(p){
 const keys=rateKeys(p);for(const k of keys)activeKeys.add(k);active++;
 const startedUtc=new Date().toISOString(),startedMs=Date.now();
 try{
   const job={page:p,url:targetUrl(p),out,fingerprint,settings,user_agent:userAgent,chrome_executable:chrome};
   const child=spawn(process.execPath,[new URL('./child.mjs',import.meta.url).pathname],{stdio:['pipe','pipe','pipe']});
   let stdout='',stderr='';child.stdout.on('data',b=>{stdout=(stdout+b).slice(-2500);});child.stderr.on('data',b=>{stderr=(stderr+b).slice(-4000);});
   child.stdin.end(JSON.stringify(job));let timedOut=false;
   const timer=setTimeout(()=>{timedOut=true;child.kill('SIGTERM');},protocol.per_navigation_wall_timeout_ms);
   const exit=await new Promise(resolve=>{child.once('error',e=>resolve({code:null,error:e.message}));child.once('exit',(code,signal)=>resolve({code,signal}));});clearTimeout(timer);
   const dest=path.join(out,'sites',p.page_id+'.json');
   if(!await exists(dest)){const now=new Date().toISOString();await fs.writeFile(dest,JSON.stringify({schema:'aro.lighthouse.page/1',page_id:p.page_id,listed_url:p.listed_url,requested_url:job.url,fingerprint,state:timedOut?'wall_timeout':'runner_error',error:stderr||exit.error||'child_exit_'+exit.code,started_utc:startedUtc,finished_utc:now,duration_ms:Date.now()-startedMs,audits:[]},null,2));}
   done.add(p.page_id);const record=JSON.parse(await fs.readFile(dest,'utf8'));
   console.log(JSON.stringify({completed:done.size,total:frame.length,page_id:p.page_id,state:record.state,audits:record.total_audits||0}));
 }finally{for(const k of keys){activeKeys.delete(k);finishedKeys.set(k,Date.now());}active--;}
}
const tasks=new Set();
while(pending.size||active){
 const passiveDone=new Set((await fs.readdir(path.join(passive,'sites'))).filter(f=>f.endsWith('.json')).map(f=>f.slice(0,-5)));
 let launched=false;
 for(const [id,p] of pending){
   if(p.url_eligible===false){pending.delete(id);await saveInvalid(p);continue;}
   if(active>=protocol.concurrency)break;
   const keys=rateKeys(p);
   if(keys.some(k=>activeKeys.has(k)||Date.now()-(finishedKeys.get(k)||0)<2000))continue;
   if(keys.some(k=>[...(dependencies.get(k)||[])].some(pageId=>!passiveDone.has(pageId))))continue;
   pending.delete(id);const task=run(p);tasks.add(task);task.finally(()=>tasks.delete(task));launched=true;
 }
 if(!launched)await sleep(1500);
}
await Promise.all(tasks);manifest.finished_utc=new Date().toISOString();manifest.completed=done.size;
await fs.writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));
console.log(JSON.stringify({complete:done.size,targets:frame.length}));
