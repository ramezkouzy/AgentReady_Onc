import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright-core';
const out=path.resolve(process.env.ARO_ANALYSIS_OUT??'outputs/analysis_2026_11_28');
const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,args:['--disable-background-networking']});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1100},deviceScaleFactor:1});
 let external=0;
 await page.route(/^https?:\/\//,route=>{external++;return route.abort();});
 await page.goto('file://'+path.join(out,'analysis_report.html'));
 await page.screenshot({path:path.join(out,'report_preview.png')});
 const findings=await page.evaluate(()=>({title:document.title,images:document.images.length,
   tables:document.querySelectorAll('table').length,viewport:innerWidth,documentWidth:document.documentElement.scrollWidth,
   headings:[...document.querySelectorAll('h2')].map(x=>x.textContent),
   imagesLoaded:[...document.images].every(x=>x.complete&&x.naturalWidth>0)}));
 await page.getByRole('heading',{name:'Model sample coverage and sensitivity tests',exact:true}).scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(out,'report_models_preview.png')});
 if(findings.documentWidth>findings.viewport||!findings.imagesLoaded||external)throw Error(JSON.stringify({findings,external}));
 await fs.writeFile(path.join(out,'report_render_verification.json'),JSON.stringify({...findings,external_requests:external},null,2));
 console.log(JSON.stringify(findings));
}finally{await browser.close();}
