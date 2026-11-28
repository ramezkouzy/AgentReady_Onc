import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import {promisify} from 'node:util';
import {chromium,request} from 'playwright-core';
import {extractDocument,tokenCoverage} from './extract.mjs';
import {targetId,targetUrl,rateKeys} from './target.mjs';
const gzip=promisify(zlib.gzip);
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
const argv=process.argv.slice(2), opt=(k,d)=>argv.includes(k)?argv[argv.indexOf(k)+1]:d;
const runDir=path.resolve(opt('--out','expanded_audit/runs/current'));
const framePath=path.resolve(opt('--frame','expanded_audit/config/frame.json'));
const protocolPath=path.resolve(opt('--protocol','expanded_audit/config/protocol.json'));
const protocol=JSON.parse(await fs.readFile(protocolPath,'utf8'));
const all=JSON.parse(await fs.readFile(framePath,'utf8'));
let frame=all;
if(argv.includes('--ids')){const ids=new Set(JSON.parse(await fs.readFile(opt('--ids'),'utf8')));frame=all.filter(x=>ids.has(targetId(x)));}
if(argv.includes('--limit'))frame=frame.slice(0,Number(opt('--limit')));
await fs.mkdir(path.join(runDir,'sites'),{recursive:true});
await fs.mkdir(path.join(runDir,'evidence'),{recursive:true});
const codeHash=sha((await fs.readFile(new URL('./collect.mjs',import.meta.url)))+(await fs.readFile(new URL('./extract.mjs',import.meta.url)))+(await fs.readFile(new URL('./target.mjs',import.meta.url))));
const protocolHash=sha(JSON.stringify(protocol));
const fingerprint=sha(codeHash+protocolHash);
let oldManifest;
try{oldManifest=JSON.parse(await fs.readFile(path.join(runDir,'manifest.json'),'utf8'));}catch{}
if(oldManifest&&oldManifest.fingerprint!==fingerprint)throw Error('Existing run uses different code/protocol; choose a new output directory.');
const browser=await chromium.launch({executablePath:protocol.chrome_executable,headless:true,args:['--disable-dev-shm-usage','--disable-quic']});
const chromeVersion=browser.version();
const playwrightVersion=JSON.parse(await fs.readFile(new URL('./node_modules/playwright-core/package.json',import.meta.url),'utf8')).version;
const ua=`Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${chromeVersion} Safari/537.36 AgentReadyOncologyResearch/${protocol.version}`;
const manifest={...(oldManifest||{}),schema:'aro.expanded/1',started_utc:oldManifest?.started_utc||new Date().toISOString(),fingerprint,code_sha256:codeHash,protocol_sha256:protocolHash,frame_sha256:sha(await fs.readFile(framePath)),target_count:frame.length,chrome:chromeVersion,playwright_core:playwrightVersion,node:process.version,user_agent:ua,protocol};
await fs.writeFile(path.join(runDir,'manifest.json'),JSON.stringify(manifest,null,2));
await fs.copyFile(protocolPath,path.join(runDir,'protocol.json'));
await fs.mkdir(path.join(runDir,'code'),{recursive:true});
for(const file of ['collect.mjs','extract.mjs','target.mjs'])await fs.copyFile(new URL('./'+file,import.meta.url),path.join(runDir,'code',file));
await fs.copyFile(framePath,path.join(runDir,'frame.json'));
const headers={'User-Agent':ua,'Accept-Language':'en-US,en;q=0.9'};
const safeHeaders=h=>Object.fromEntries(Object.entries(h).filter(([k])=>['content-type','content-length','last-modified','etag','x-robots-tag','cf-mitigated','server','location','retry-after'].includes(k.toLowerCase())));
function allowedUrl(url){
  try{const u=new URL(url);if(!['http:','https:'].includes(u.protocol)||u.username||u.password)return false;
    const h=u.hostname.toLowerCase();return !(/^(?:localhost|127\.|0\.|10\.|192\.168\.|169\.254\.|172\.(?:1[6-9]|2\d|3[01])\.|\[::1\])/.test(h)||h.endsWith('.local'));}catch{return false;}
}
const htmlType=t=>/text\/html|application\/xhtml\+xml/i.test(t||'');
function decodeHtml(body,type){
  const hint=body.subarray(0,4096).toString('ascii');
  const encoding=(type||'').match(/charset\s*=\s*["']?([^;\s"']+)/i)?.[1]||hint.match(/<meta[^>]+charset\s*=\s*["']?([^\s"'/>]+)/i)?.[1]||'utf-8';
  try{return {text:new TextDecoder(encoding).decode(body),encoding};}catch{return {text:body.toString('utf8'),encoding:'utf-8-fallback'};}
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const deadline=async(p,ms)=>Promise.race([p,new Promise((_,reject)=>{const t=setTimeout(()=>reject(Error('operation_timeout')),ms);t.unref();})]);
async function archive(id,label,body){
  const rel=`evidence/${id}.${label}.gz`;
  await fs.writeFile(path.join(runDir,rel),await gzip(Buffer.from(body)));
  return {path:rel,sha256:sha(body),bytes:Buffer.byteLength(body)};
}
async function httpFetch(ctx,url){
  const chain=[];let r;
  for(let i=0;i<=10;i++){
    if(!allowedUrl(url))throw Error('nonpublic_or_unsupported_redirect');
    r=await ctx.get(url,{timeout:protocol.http_timeout_ms,maxRedirects:0,failOnStatusCode:false});
    const h=r.headers();chain.push({url:r.url(),status:r.status(),headers:safeHeaders(h)});
    if([301,302,303,307,308].includes(r.status())&&h.location){url=new URL(h.location,r.url()).href;await r.dispose();continue;}
    const body=await r.body();return {status:r.status(),url:r.url(),headers:safeHeaders(h),chain,body};
  }
  throw Error('redirect_limit');
}
function observationState(status,headers,extraction,url){
  if(url&&/^(?:chrome-error|about):/.test(url))return 'browser_error';
  if(status==null)return 'network_error';
  if(status<200||status>=300)return 'http_error';
  if(/challenge/i.test(headers?.['cf-mitigated']||'')||extraction?.challenge_title_or_text)return 'challenge_signature';
  if(!htmlType(headers?.['content-type']))return 'non_html';
  if(!extraction)return 'extraction_error';
  return 'measured';
}
let done=0, skipped=0, next=0;
const start=Date.now();const outcomes={};
async function collect(site){
  const id=targetId(site);
  try{const saved=JSON.parse(await fs.readFile(path.join(runDir,'sites',id+'.json'),'utf8'));if(saved.fingerprint===fingerprint){skipped++;return;}}catch{}
  let requestedUrl;
  try{requestedUrl=targetUrl(site);if(site.url_eligible===false)throw Error(site.url_issue||'invalid_url');}
  catch(e){
    const utc=new Date().toISOString();
    const invalid={schema:'aro.expanded.page/1',fingerprint,...site,requested_url:site.target_url,started_utc:utc,finished_utc:utc,duration_ms:0,
      http:{state:'invalid_url',error:String(e.message)},browser:{state:'invalid_url',navigation_error:String(e.message)},metrics:{},warnings:['target_not_requested_invalid_url']};
    const tmp=path.join(runDir,'sites',id+'.tmp');await fs.writeFile(tmp,JSON.stringify(invalid,null,2));await fs.rename(tmp,path.join(runDir,'sites',id+'.json'));
    done++;outcomes['invalid_url/invalid_url']=(outcomes['invalid_url/invalid_url']||0)+1;
    console.log(JSON.stringify({done,skipped,total:frame.length,id,http:'invalid_url',browser:'invalid_url',elapsed_s:Math.round((Date.now()-start)/1000)}));return;
  }
  const record={schema:site.page_id?'aro.expanded.page/1':'aro.expanded.site/1',fingerprint,...site,requested_url:requestedUrl,started_utc:new Date().toISOString(),http:{},browser:{},metrics:{},warnings:[]};
  const api=await request.newContext({userAgent:ua,extraHTTPHeaders:{'Accept-Language':headers['Accept-Language']},ignoreHTTPSErrors:false});
  const context=await browser.newContext({userAgent:ua,locale:'en-US',viewport:protocol.viewport,ignoreHTTPSErrors:false,acceptDownloads:false,serviceWorkers:'block'});
  context.setDefaultTimeout(protocol.operation_timeout_ms);
  const page=await context.newPage();
  page.on('dialog',d=>d.dismiss().catch(()=>{}));
  const blockedRequests=[];
  await context.route('**/*',route=>{
    const r=route.request();
    if(!allowedUrl(r.url())||r.resourceType()==='media'){
      if(blockedRequests.length<100)blockedRequests.push({url:r.url(),method:r.method(),type:r.resourceType(),reason:r.resourceType()==='media'?'media_policy':'nonpublic_or_unsupported_url'});
      return route.abort();
    }
    return route.continue();
  });
  const chain=[];let lastMain=null;
  const bodyPromises=new WeakMap();
  page.on('response',r=>{try{if(r.request().isNavigationRequest()&&r.frame()===page.mainFrame()){lastMain=r;bodyPromises.set(r,r.body().catch(()=>null));chain.push({url:r.url(),status:r.status(),headers:safeHeaders(r.headers()),utc:new Date().toISOString()});}}catch{}});
  let httpHtml=null,browserHtml=null,renderedHtml=null;
  try{
    const hs=Date.now();
    try{
      const h=await httpFetch(api,requestedUrl);
      record.http={status:h.status,url:h.url,headers:h.headers,chain:h.chain,duration_ms:Date.now()-hs};
      if(h.body.length<=protocol.max_html_bytes&&htmlType(h.headers['content-type'])){const decoded=decodeHtml(h.body,h.headers['content-type']);httpHtml=decoded.text;record.http.encoding=decoded.encoding;record.http.archive=await archive(id,'http.html',h.body);}
      else if(h.body.length>protocol.max_html_bytes)record.warnings.push('http_body_over_limit');
    }catch(e){record.http={error:String(e.message).slice(0,600),duration_ms:Date.now()-hs};}
    await sleep(protocol.between_client_delay_ms);
    const bs=Date.now();
    try{await page.goto(requestedUrl,{waitUntil:'domcontentloaded',timeout:protocol.navigation_timeout_ms});}
    catch(e){record.browser.navigation_error=String(e.message).slice(0,600);}
    await sleep(protocol.render_wait_ms);
    record.browser={...record.browser,url:page.url(),status:lastMain?.status()??null,headers:lastMain?safeHeaders(lastMain.headers()):{},chain,duration_ms:Date.now()-bs};
    let capturedMain=lastMain;
    try{
      if(lastMain&&htmlType(lastMain.headers()['content-type'])){
        const b=await deadline(bodyPromises.get(capturedMain)||capturedMain.body(),protocol.operation_timeout_ms);
        if(b&&b.length<=protocol.max_html_bytes){const decoded=decodeHtml(b,capturedMain.headers()['content-type']);browserHtml=decoded.text;record.browser.encoding=decoded.encoding;record.browser.initial_archive=await archive(id,'browser_initial.html',b);}
        else if(!b)record.warnings.push('browser_initial_body_unavailable');
        else record.warnings.push('browser_initial_body_over_limit');
      }
      if(page.url()!=='about:blank'){
        renderedHtml=await deadline(page.content(),protocol.operation_timeout_ms);
        if(Buffer.byteLength(renderedHtml)<=protocol.max_html_bytes)record.browser.rendered_archive=await archive(id,'browser_rendered.html',renderedHtml);
        else{renderedHtml=null;record.warnings.push('rendered_body_over_limit');}
      }
    }catch(e){record.warnings.push('body_capture:'+e.message.slice(0,200));}
    // Parse offline copies in a separate, network-denied context, so parsing a
    // server payload cannot load embedded resources or execute website scripts.
    const parserContext=await browser.newContext({javaScriptEnabled:true,serviceWorkers:'block'});
    await parserContext.route('**/*',r=>r.abort());
    const parser=await parserContext.newPage();
    const analyses={};
    for(const [label,html,url] of [['http',httpHtml,record.http.url],['initial',browserHtml,record.browser.url]]){
      if(html){try{analyses[label]=await deadline(parser.evaluate(extractDocument,{html,baseUrl:url||requestedUrl,rendered:false}),protocol.operation_timeout_ms);}catch(e){record.warnings.push(label+'_extract:'+e.message.slice(0,150));}}
    }
    await parserContext.close();
    if(renderedHtml){try{analyses.rendered=await deadline(page.evaluate(extractDocument,{baseUrl:record.browser.url,rendered:true}),protocol.operation_timeout_ms);}catch(e){record.warnings.push('rendered_extract:'+e.message.slice(0,150));}}
    // Never combine an old response with a new DOM following a late redirect.
    if(capturedMain!==lastMain){delete analyses.initial;delete analyses.rendered;record.warnings.push('main_navigation_changed_during_capture');}
    record.browser.url=page.url();record.browser.status=lastMain?.status()??null;record.browser.headers=lastMain?safeHeaders(lastMain.headers()):{};
    record.browser.blocked_resource_requests=blockedRequests;
    record.http.state=observationState(record.http.status,record.http.headers,analyses.http,record.http.url);
    record.browser.state=observationState(record.browser.status,record.browser.headers,analyses.rendered,record.browser.url);
    record.browser.challenge_encountered=chain.some(c=>[401,403,429,503].includes(c.status)||/challenge/i.test(c.headers['cf-mitigated']||''));
    record.browser.challenge_resolved=record.browser.challenge_encountered&&record.browser.state==='measured';
    const usableHttp=record.http.state==='measured',usableBrowser=record.browser.state==='measured';
    for(const [label,a] of Object.entries(analyses)){
      const valid=label==='http'?usableHttp:usableBrowser;
      // Preserve failed-page evidence but never count a challenge/error page's
      // missing metadata as a true negative on a hospital page.
      const {main_text,evidence,...numbers}=a;
      record[ label==='http'?'http':'browser'][label+'_evidence']=await archive(id,label+'.analysis.json',JSON.stringify(a));
      if(valid)for(const [k,v] of Object.entries(numbers))record.metrics[label+'_'+k]=v;
    }
    if(usableBrowser&&analyses.initial&&analyses.rendered){
      record.metrics.initial_html_token_coverage=tokenCoverage(analyses.initial.main_text,analyses.rendered.main_text);
      record.metrics.initial_to_rendered_token_ratio=analyses.rendered.main_tokens>=50?analyses.initial.main_tokens/analyses.rendered.main_tokens:null;
      const initialLinks=new Set(analyses.initial.evidence.links.filter(x=>x.url).map(x=>x.url));
      const renderLinks=new Set(analyses.rendered.evidence.links.filter(x=>x.url).map(x=>x.url));
      record.metrics.initial_html_link_coverage=renderLinks.size?[...renderLinks].filter(u=>initialLinks.has(u)).length/renderLinks.size:null;
    }
    if(usableHttp&&usableBrowser&&analyses.http&&analyses.rendered){
      record.metrics.http_to_rendered_token_coverage=tokenCoverage(analyses.http.main_text,analyses.rendered.main_text);
      record.metrics.clients_same_final_url=record.http.url===record.browser.url;
    }
    if(argv.includes('--screenshots')||record.browser.state!=='measured'){
      try{const rel=`evidence/${id}.png`;await deadline(page.screenshot({path:path.join(runDir,rel),fullPage:false,timeout:protocol.operation_timeout_ms}),protocol.operation_timeout_ms+1000);record.browser.screenshot=rel;}catch{}
    }
  }catch(e){record.collector_error=String(e.stack||e).slice(0,1800);}
  finally{await api.dispose().catch(()=>{});await context.close().catch(()=>{});}
  record.finished_utc=new Date().toISOString();record.duration_ms=Date.parse(record.finished_utc)-Date.parse(record.started_utc);
  const tmp=path.join(runDir,'sites',id+'.tmp');await fs.writeFile(tmp,JSON.stringify(record,null,2));await fs.rename(tmp,path.join(runDir,'sites',id+'.json'));
  done++;const state=(record.http.state||'collector_error')+'/'+(record.browser.state||'collector_error');outcomes[state]=(outcomes[state]||0)+1;
  console.log(JSON.stringify({done,skipped,total:frame.length,id,http:record.http.state,browser:record.browser.state,elapsed_s:Math.round((Date.now()-start)/1000)}));
}
const rateTails=new Map();
async function rateLimitedCollect(site){
  const keys=rateKeys(site),previous=keys.map(k=>rateTails.get(k)||Promise.resolve());
  let release;const gate=new Promise(r=>{release=r;});
  for(const k of keys)rateTails.set(k,gate);
  await Promise.all(previous);
  try{await sleep(protocol.between_target_gap_ms||0);await collect(site);}finally{release();}
}
async function worker(){while(next<frame.length){const site=frame[next++];await rateLimitedCollect(site);}}
try{await Promise.all(Array.from({length:protocol.concurrency},worker));}
finally{await browser.close();manifest.finished_utc=new Date().toISOString();manifest.completed_this_invocation=done;manifest.skipped_already_completed=skipped;manifest.outcomes_this_invocation=outcomes;await fs.writeFile(path.join(runDir,'manifest.json'),JSON.stringify(manifest,null,2));}
