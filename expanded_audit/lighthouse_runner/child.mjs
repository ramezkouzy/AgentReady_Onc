/** One fresh Chrome/Lighthouse navigation; invoked by the resumable scheduler. */
import fs from 'node:fs/promises';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import lighthouse,{desktopConfig} from 'lighthouse';
import {launch} from 'chrome-launcher';
import puppeteer from 'puppeteer-core';
let input='';for await(const chunk of process.stdin)input+=chunk;
const job=JSON.parse(input);const start=Date.now();let chrome,connection;
process.once('SIGTERM',async()=>{try{await connection?.disconnect();}catch{}try{await chrome?.kill();}catch{}process.exit(143);});
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const record={schema:'aro.lighthouse.page/1',page_id:job.page.page_id,listed_url:job.page.listed_url,requested_url:job.url,
 fingerprint:job.fingerprint,started_utc:new Date().toISOString(),attempt:1,navigation_chain:[],audits:[]};
try{
 chrome=await launch({chromePath:job.chrome_executable,chromeFlags:['--headless=new','--disable-gpu','--disable-quic','--disable-dev-shm-usage','--no-first-run','--no-default-browser-check','--user-agent='+job.user_agent],logLevel:'silent'});
 connection=await puppeteer.connect({browserURL:'http://127.0.0.1:'+chrome.port,defaultViewport:null});
 const page=await connection.newPage();page.on('dialog',d=>d.dismiss().catch(()=>{}));
 const session=await page.createCDPSession();await session.send('Network.enable');await session.send('Page.enable');
 const mainFrame=(await session.send('Page.getFrameTree')).frameTree.frame.id;
 const safeHeaders=h=>Object.fromEntries(Object.entries(h||{}).filter(([k])=>['content-type','server','cf-mitigated','x-amzn-waf-action','location'].includes(k.toLowerCase())).map(([k,v])=>[k.toLowerCase(),v]));
 session.on('Network.requestWillBeSent',p=>{if(p.frameId===mainFrame&&p.type==='Document'&&p.redirectResponse){const x=p.redirectResponse;record.navigation_chain.push({url:x.url,status:x.status,headers:safeHeaders(x.headers)});}});
 session.on('Network.responseReceived',p=>{if(p.frameId===mainFrame&&p.type==='Document'){const x=p.response;record.navigation_chain.push({url:x.url,status:x.status,headers:safeHeaders(x.headers)});}});
 const config={...desktopConfig,settings:{...desktopConfig.settings,...job.settings,emulatedUserAgent:job.user_agent,extraHeaders:{'User-Agent':job.user_agent}}};
 const result=await lighthouse(job.url,{port:chrome.port,logLevel:'error',output:'json'},config,page);
 if(!result?.lhr)throw Error('no_lighthouse_report');
 const lhr=result.lhr;
 if(lhr.lighthouseVersion!=='13.6.0')throw Error('lighthouse_version_mismatch');
 const raw=Buffer.from(JSON.stringify(lhr));
 const filename=job.page.page_id+'.lhr.json.gz';await fs.writeFile(path.join(job.out,'reports',filename),zlib.gzipSync(raw));
 record.report={path:'reports/'+filename,sha256:sha(raw),bytes:raw.length};
 record.lighthouse_version=lhr.lighthouseVersion;record.fetch_time=lhr.fetchTime;
 record.final_url=lhr.finalDisplayedUrl||lhr.finalUrl||lhr.mainDocumentUrl;
 record.main_document_url=lhr.mainDocumentUrl;record.runtime_error=lhr.runtimeError||null;
 record.run_warnings=lhr.runWarnings||[];record.config_settings=lhr.configSettings;
 record.environment=lhr.environment;record.categories=lhr.categories;
 const main=record.navigation_chain.filter(x=>x.url===lhr.mainDocumentUrl).at(-1);
 record.http_status=main?.status??null;
 record.challenge_encountered=record.navigation_chain.some(x=>[401,403,429,503].includes(x.status));
 record.state=lhr.runtimeError?'lighthouse_error':'measured';
 if(record.http_status!==null&&(record.http_status<200||record.http_status>=300))record.state='http_error';
 try{record.page_snapshot=await Promise.race([page.evaluate(()=>({title:document.title,body_text_snippet:(document.body?.innerText||'').slice(0,3000),url:location.href})),new Promise((_,reject)=>{const t=setTimeout(()=>reject(Error('snapshot_timeout')),5000);t.unref();})]);}catch{}
 const title=record.page_snapshot?.title||'',body=record.page_snapshot?.body_text_snippet||'';
 record.challenge_signature=/just a moment|attention required.*cloudflare|^(?:access denied|request rejected|pardon our interruption|403 forbidden|forbidden|bot verification|security verification)/i.test(title)||/incapsula incident id|powered by imperva|verify (?:that )?you(?:'re| are) (?:a )?human|performing security verification/i.test(body)||/challenge/i.test(main?.headers?.['cf-mitigated']||'');
 if(record.state==='measured'&&record.challenge_signature)record.state='challenge_signature';
 const groups=new Map();
 for(const [category,c] of Object.entries(lhr.categories||{}))for(const ref of c.auditRefs||[]){if(!groups.has(ref.id))groups.set(ref.id,[]);groups.get(ref.id).push(category);}
 for(const [id,a] of Object.entries(lhr.audits||{}))record.audits.push({id,score:a.score,scoreDisplayMode:a.scoreDisplayMode,
   numericValue:a.numericValue??null,numericUnit:a.numericUnit??null,errorMessage:a.errorMessage??null,warnings:a.warnings||[],
   title:a.title,categories:groups.get(id)||[],details_type:a.details?.type||null,details_item_count:Array.isArray(a.details?.items)?a.details.items.length:null});
 record.accessibility_score=record.state==='measured'?(lhr.categories?.accessibility?.score??null):null;
 record.agentic_category_score=record.state==='measured'?(lhr.categories?.['agentic-browsing']?.score??null):null;
 record.layout_shift=record.state==='measured'?(lhr.audits?.['cumulative-layout-shift']?.numericValue??null):null;
 record.total_audits=record.audits.length;
}catch(e){record.state='runner_error';record.error=String(e.stack||e).slice(0,2500);}
finally{try{await connection?.disconnect();}catch{}try{await chrome?.kill();}catch{}}
record.finished_utc=new Date().toISOString();record.duration_ms=Date.now()-start;
const dst=path.join(job.out,'sites',job.page.page_id+'.json');
await fs.writeFile(dst+'.tmp',JSON.stringify(record,null,2));await fs.rename(dst+'.tmp',dst);
console.log(JSON.stringify({page_id:record.page_id,state:record.state,audits:record.total_audits||0,duration_ms:record.duration_ms}));
