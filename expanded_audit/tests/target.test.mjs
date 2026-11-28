import {test} from 'node:test';
import assert from 'node:assert/strict';
import {targetId,targetUrl,rateKeys} from '../target.mjs';
test('listed program path, query and fragment are retained without an extra slash',()=>{
 const s={page_id:'p-1',target_url:'https://care.example/locations/cancer?campus=a#contact'};
 assert.equal(targetUrl(s),s.target_url);assert.equal(targetId(s),'p-1');
});
test('root-origin fallback remains a root and unsafe target schemes are rejected',()=>{
 assert.equal(targetUrl({website:'https://care.example'}),'https://care.example/');
 assert.throws(()=>targetUrl({target_url:'file:///tmp/test'}));
 assert.throws(()=>targetUrl({target_url:'https://person:secret@care.example/path'}));
});
test('distinct listed pages share a rate limit by mapped domain and requested hostname',()=>{
 const a=rateKeys({target_url:'https://care.example/a',domain_site_ids:['care.example']});
 const b=rateKeys({target_url:'https://care.example/b',domain_site_ids:['care.example']});
 assert.deepEqual(a,b);assert.equal(a.length,2);
});
test('malformed URLs reach an invalid-target checkpoint rather than crashing the queue',()=>{
 assert.deepEqual(rateKeys({page_id:'bad',target_url:'https://www. invalid.org'}),['invalid:bad']);
 assert.deepEqual(rateKeys({page_id:'bad2',target_url:'https://?',url_eligible:false}),['invalid:bad2']);
});
