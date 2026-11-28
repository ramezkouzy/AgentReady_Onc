/** Missing-variable follow-up only. No Lighthouse/Cloudflare SDK, credentials or scan calls. */
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import dns from 'node:dns/promises';
import {chromium, request} from 'playwright-core';
import {extractDocument} from './extract.mjs';
const args=process.argv.slice(2), opt=(key,fallback)=>args.includes(key)?args[args.indexOf(key)+1]:fallback;
const base=path.resolve(opt('--base','outputs/composite_recovery_2026_11_28'));
const jobFile=path.resolve(opt('--jobs',path.join(base,'page_jobs.json')));
const run=path.resolve(opt('--out',path.join(base,'page_checks')));
const protocol=JSON.parse(await fs.readFile(path.join(base,'targeted_protocol.json'),'utf8'));
const jobs=JSON.parse(await fs.readFile(jobFile,'utf8'));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const code=await fs.readFile(new URL('./targeted_composite.mjs',import.meta.url));
const fingerprint=sha(Buffer.concat([code,await fs.readFile(path.join(base,'targeted_protocol.json')),await fs.readFile(jobFile)]));
await fs.mkdir(path.join(run,'sites'),{recursive:true});await fs.mkdir(path.join(run,'evidence'),{recursive:true});
let old;try{old=JSON.parse(await fs.readFile(path.join(run,'manifest.json'),'utf8'));}catch{}
if(old&&old.fingerprint!==fingerprint)throw Error('Frozen jobs/code/protocol changed; use a new run directory');
const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--disable-dev-shm-usage','--disable-quic']});
const ua=`Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${browser.version()} Safari/537.36 AgentReadyOncologyResearch/1.1.1`;
const manifest={...(old||{}),schema:'aro.targeted-composite/1',fingerprint,started_utc:old?.started_utc||new Date().toISOString(),job_count:jobs.length,code_sha256:sha(code),jobs_sha256:sha(await fs.readFile(jobFile)),protocol_sha256:sha(await fs.readFile(path.join(base,'targeted_protocol.json'))),user_agent:ua,node:process.version,chrome:browser.version(),lighthouse_scans:0,cloudflare_scans:0};
await fs.writeFile(path.join(run,'manifest.json'),JSON.stringify(manifest,null,2));
const safeHeaders=h=>Object.fromEntries(Object.entries(h).filter(([k])=>['content-type','content-length','last-modified','etag','x-robots-tag','cf-mitigated','server','location','retry-after','link','www-authenticate','vary'].includes(k.toLowerCase())));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const deadline=(promise,ms)=>{let timer;return Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('capture_timeout')),ms);})]).finally(()=>clearTimeout(timer));};
const dnsCache=new Map();
function safeSyntax(s){try{const u=new URL(s);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password&&!/^(?:localhost|127\.|0\.|10\.|192\.168\.|169\.254\.|172\.(?:1[6-9]|2\d|3[01])\.|\[::1\])/.test(u.hostname)&&!u.hostname.endsWith('.local');}catch{return false;}}
async function publicURL(s){
 if(!safeSyntax(s))throw Error('nonpublic_or_unsupported_url');const host=new URL(s).hostname;
 if(!dnsCache.has(host))dnsCache.set(host,dns.lookup(host,{all:true}).then(rows=>{if(rows.some(r=>/^(?:127\.|0\.|10\.|192\.168\.|169\.254\.|172\.(?:1[6-9]|2\d|3[01])\.|::1$|f[cd][0-9a-f]{2}:|fe80:)/i.test(r.address)))throw Error('nonpublic_dns_address');return true;}));
 await dnsCache.get(host);
}
function decode(body,type){const enc=(type||'').match(/charset\s*=\s*["']?([^;\s"']+)/i)?.[1]||'utf-8';try{return {text:new TextDecoder(enc).decode(body),encoding:enc};}catch{return {text:body.toString('utf8'),encoding:'utf-8-fallback'};}}
const htmlType=t=>/text\/html|application\/xhtml\+xml/i.test(t||'');
async function archive(id,label,bytes){const body=Buffer.from(bytes);const rel=`evidence/${id}.${label}.gz`;await fs.writeFile(path.join(run,rel),zlib.gzipSync(body));return {path:rel,sha256:sha(body),bytes:body.length};}
async function get(ctx,url,headers={}){
 const chain=[];
 for(let i=0;i<=protocol.max_redirects;i++){
  await publicURL(url);
  const r=await ctx.get(url,{headers,timeout:protocol.http_timeout_ms,maxRedirects:0,failOnStatusCode:false});
  const h=r.headers(),status=r.status();chain.push({url:r.url(),status,headers:safeHeaders(h)});
  if([301,302,303,307,308].includes(status)&&h.location){url=new URL(h.location,r.url()).href;await r.dispose();continue;}
  let body=await r.body();const truncated=body.length>protocol.max_body_bytes;if(truncated)body=body.subarray(0,protocol.max_body_bytes);
  const result={url:r.url(),status,headers:safeHeaders(h),chain,body,truncated};await r.dispose();return result;
 }throw Error('redirect_limit');
}
function state(status,h,a,url){if(url&&/^(?:about|chrome-error):/.test(url))return 'browser_error';if(status==null)return 'network_error';if(status<200||status>=300)return 'http_error';if(/challenge/i.test(h?.['cf-mitigated']||'')||a?.challenge_title_or_text)return 'challenge_signature';if(!htmlType(h?.['content-type']))return 'non_html';return a?'measured':'extraction_error';}
async function collect(job,parser){
 const file=path.join(run,'sites',job.job_id+'.json');
 try{const saved=JSON.parse(await fs.readFile(file,'utf8'));if(saved.fingerprint===fingerprint)return {skipped:true};}catch{}
 const rec={schema:'aro.targeted-composite/1',fingerprint,...job,requested_url:job.url,started_utc:new Date().toISOString(),http:{},browser:{},warnings:[]};
 const api=await request.newContext({userAgent:ua,extraHTTPHeaders:{'Accept-Language':'en-US,en;q=0.9'},ignoreHTTPSErrors:false});
 let context;
 try{
  if(job.kind!=='page'){
   try{const r=await get(api,job.url,job.headers||{});const {body,...meta}=r;rec.response={...meta,body_archive:await archive(job.job_id,'response',body)};}
   catch(e){rec.response={error:String(e.message).slice(0,700)};}
  }else{
   if(job.needs_http){
    try{const r=await get(api,job.url);const {body,...meta}=r;rec.http=meta;
     let a;
     if(!r.truncated&&htmlType(r.headers['content-type'])){const decoded=decode(body,r.headers['content-type']);rec.http.encoding=decoded.encoding;
      a=await parser.evaluate(extractDocument,{html:decoded.text,baseUrl:r.url,rendered:false});
      rec.http.http_evidence=await archive(job.job_id,'http.analysis.json',JSON.stringify(a));
      rec.http.archive=await archive(job.job_id,'http.html',body);}
     rec.http.state=state(r.status,r.headers,a,r.url);
    }catch(e){rec.http={state:'network_error',error:String(e.message).slice(0,700)};}
   }
   if(job.needs_browser){
    await sleep(protocol.per_host_gap_ms);
    context=await browser.newContext({userAgent:ua,locale:'en-US',viewport:{width:1350,height:940},ignoreHTTPSErrors:false,acceptDownloads:false,serviceWorkers:'block'});
    context.setDefaultTimeout(10000);await context.route('**/*',route=>{const req=route.request();return !safeSyntax(req.url())||req.resourceType()==='media'?route.abort():route.continue();});
    const page=await context.newPage();page.on('dialog',d=>d.dismiss().catch(()=>{}));let last=null;const chain=[],bodies=new WeakMap();
    page.on('response',r=>{try{if(r.request().isNavigationRequest()&&r.frame()===page.mainFrame()){last=r;bodies.set(r,r.body().catch(()=>null));chain.push({url:r.url(),status:r.status(),headers:safeHeaders(r.headers())});}}catch{}});
    try{await publicURL(job.url);await page.goto(job.url,{waitUntil:'domcontentloaded',timeout:protocol.navigation_timeout_ms});}catch(e){rec.browser.navigation_error=String(e.message).slice(0,700);}
    await sleep(protocol.render_wait_ms);const captured=last;
    rec.browser={...rec.browser,url:page.url(),status:last?.status()??null,headers:last?safeHeaders(last.headers()):{},chain};
    let initial,rendered;
    try{
     if(captured&&htmlType(captured.headers()['content-type'])){const b=await deadline(bodies.get(captured),10000);if(b&&b.length<=protocol.max_body_bytes){const decoded=decode(b,captured.headers()['content-type']);rec.browser.encoding=decoded.encoding;initial=await parser.evaluate(extractDocument,{html:decoded.text,baseUrl:rec.browser.url,rendered:false});rec.browser.initial_archive=await archive(job.job_id,'browser_initial.html',b);rec.browser.initial_evidence=await archive(job.job_id,'initial.analysis.json',JSON.stringify(initial));}}
     if(page.url()!=='about:blank'){const body=await page.content();if(Buffer.byteLength(body)<=protocol.max_body_bytes){rendered=await page.evaluate(extractDocument,{baseUrl:page.url(),rendered:true});rec.browser.rendered_archive=await archive(job.job_id,'browser_rendered.html',body);rec.browser.rendered_evidence=await archive(job.job_id,'rendered.analysis.json',JSON.stringify(rendered));}}
    }catch(e){rec.warnings.push('capture_or_extract:'+String(e.message).slice(0,500));}
    if(captured!==last){initial=rendered=null;delete rec.browser.initial_evidence;delete rec.browser.rendered_evidence;rec.warnings.push('main_navigation_changed_during_capture');}
    rec.browser.url=page.url();rec.browser.status=last?.status()??null;rec.browser.headers=last?safeHeaders(last.headers()):{};
    rec.browser.state=state(rec.browser.status,rec.browser.headers,rendered,rec.browser.url);
   }
  }
 }catch(e){rec.collector_error=String(e.stack||e).slice(0,1200);}
 finally{await api.dispose().catch(()=>{});await context?.close().catch(()=>{});}
 rec.finished_utc=new Date().toISOString();const tmp=file+'.tmp';await fs.writeFile(tmp,JSON.stringify(rec,null,2));await fs.rename(tmp,file);return rec;
}
// Work-conserving scheduler: one active job per host/mapped domain, 2 s between jobs.
let pending=[...jobs],active=0,done=0,skipped=0;const busy=new Set(),nextAllowed=new Map(),outcomes={};
function keys(j){return [...new Set([new URL(j.url).hostname,...(j.rate_keys||[])])];}
function take(){const now=Date.now(),i=pending.findIndex(j=>keys(j).every(k=>!busy.has(k)&&(nextAllowed.get(k)||0)<=now));if(i<0)return null;const j=pending.splice(i,1)[0];for(const k of keys(j))busy.add(k);active++;return j;}
async function worker(){
 const ctx=await browser.newContext({serviceWorkers:'block'});await ctx.route('**/*',r=>r.abort());const parser=await ctx.newPage();
 try{while(pending.length||active){const j=take();if(!j){await sleep(100);continue;}try{const result=await collect(j,parser);if(result.skipped)skipped++;else{done++;const outcome=j.kind==='page'?`${result.http?.state||'not_requested'}/${result.browser?.state||'not_requested'}`:String(result.response?.status||'network_error');outcomes[outcome]=(outcomes[outcome]||0)+1;}if((done+skipped)%10===0)console.log(JSON.stringify({done,skipped,total:jobs.length,remaining:pending.length,outcomes}));}finally{active--;for(const k of keys(j)){busy.delete(k);nextAllowed.set(k,Date.now()+protocol.per_host_gap_ms);}}}}
 finally{await ctx.close();}
}
try{await Promise.all(Array.from({length:protocol.concurrency},worker));}
finally{await browser.close();manifest.finished_utc=new Date().toISOString();manifest.completed_this_invocation=done;manifest.skipped=skipped;manifest.outcomes=outcomes;await fs.writeFile(path.join(run,'manifest.json'),JSON.stringify(manifest,null,2));console.log(JSON.stringify({finished:true,...manifest}));}
