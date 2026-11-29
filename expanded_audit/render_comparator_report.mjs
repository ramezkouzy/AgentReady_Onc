import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright-core';
const out=path.resolve(process.env.ARO_COMPARATOR_OUT??'outputs/comparator_panels_2026_11_28');
const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--disable-background-networking']});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1100}});let external=0;
 await page.route(/^https?:\/\//,r=>{external++;return r.abort();});
 await page.goto('file://'+path.join(out,'comparator_report.html'));
 const result=await page.evaluate(()=>({title:document.title,viewport:innerWidth,width:document.documentElement.scrollWidth,images:document.images.length,loaded:[...document.images].every(x=>x.complete&&x.naturalWidth>0),tables:document.querySelectorAll('table').length}));
 await page.screenshot({path:path.join(out,'report_preview.png')});
 await page.getByRole('heading',{name:'Machine-readable discovery signals',exact:true}).scrollIntoViewIfNeeded();await page.screenshot({path:path.join(out,'signals_preview.png')});
 if(result.width>result.viewport||!result.loaded||external)throw Error(JSON.stringify({...result,external}));
 await fs.writeFile(path.join(out,'render_verification.json'),JSON.stringify({...result,external_requests:external},null,2));console.log(JSON.stringify(result));
}finally{await browser.close();}
