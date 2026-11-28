import {test, before, after} from 'node:test';
import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
import {extractDocument,tokenCoverage} from '../extract.mjs';
let browser,context,page;
before(async()=>{browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});context=await browser.newContext();await context.route('**/*',r=>r.abort());page=await context.newPage();});
after(async()=>{await context?.close();await browser?.close();});
const extract=async html=>page.evaluate(extractDocument,{html,baseUrl:'https://hospital.example/',rendered:false});
test('multiset coverage respects repetitions and a minimum target length',()=>{
 assert.equal(tokenCoverage('cancer','cancer '.repeat(60)),1/60);
 assert.equal(tokenCoverage('one','one two'),null);
 assert.equal(tokenCoverage('cancer '.repeat(60),'cancer '.repeat(60)),1);
});
test('JSON-LD graph, contact completeness, malformed blocks, canonical and dates',async()=>{
 const r=await extract(`<html lang="en"><head><title>Hospital</title><link rel="canonical" href="/care"><link rel="canonical"><script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"Hospital","name":"Example","telephone":"123","address":{"streetAddress":"Example"},"dateModified":"2026-02-30"},{"@type":"ContactPoint","telephone":"456"}]}</script><script type="application/ld+json">invalid</script></head><body><main><h1>Care</h1>${'care '.repeat(60)}<time datetime="2026-02-28"></time></main></body></html>`);
 assert.equal(r.jsonld_block_count,2);assert.equal(r.jsonld_parseable_count,1);assert.equal(r.jsonld_invalid_count,1);
 assert.equal(r.medical_schema_name_telephone_address_count,1);assert.equal(r.schema_contactpoint_object_count,1);
 assert.equal(r.canonical_count,2);assert.equal(r.canonical_valid_http_count,1);
 assert.equal(r.machine_date_evidence_count,2);assert.equal(r.machine_date_iso_count,1);
});
test('names distinguish unlabeled, generic, image-alt and ARIA references',async()=>{
 const r=await extract(`<body><main>${'care '.repeat(60)}<span id="label">Cancer care</span><a href="/a" aria-labelledby="label"></a><a href="/b">Learn more</a><a href="/c"><img alt="Appointments"></a><a href="/d"></a><a href="tel:123">Call</a></main></body>`);
 assert.equal(r.http_anchor_count,4);assert.equal(r.unnamed_http_anchor_count,1);assert.equal(r.generic_named_http_anchor_count,1);assert.equal(r.telephone_anchor_count,1);
});
test('passive HTML versus rendered JavaScript content and CSS visibility',async()=>{
 const html=`<html><head><style>.hidden{display:none}</style></head><body><nav>${'navigation '.repeat(100)}</nav><main id="main"><span class="hidden">hidden</span></main><script>document.getElementById('main').append(document.createTextNode('newcontent '.repeat(100)));</script></body></html>`;
 const initial=await extract(html);await page.setContent(html);
 const rendered=await page.evaluate(extractDocument,{baseUrl:'https://hospital.example/',rendered:true});
 assert.equal(rendered.main_tokens,100);assert.equal(tokenCoverage(initial.main_text,rendered.main_text),0);
 assert.ok(!rendered.main_text.includes('navigation'));assert.ok(!rendered.main_text.includes('hidden'));
});
test('challenge signature is captured rather than scored as normal content',async()=>{
 const r=await extract('<title>Just a moment...</title><body>Checking your browser</body>');assert.equal(r.challenge_title_or_text,true);
});
