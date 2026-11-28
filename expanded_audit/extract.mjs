/** Deterministic homepage measurements. Runs in an isolated Chromium document.
 * No LLM classification, link following, form interaction, or clinical judgments.
 */
export function extractDocument({html = null, baseUrl, rendered = false}) {
  const doc = rendered ? document : new DOMParser().parseFromString(html, 'text/html');
  const compact = s => String(s || '').replace(/\s+/g, ' ').trim();
  const tokens = s => (String(s || '').toLowerCase().match(/[\p{L}\p{N}]+/gu) || []);
  const safeUrl = s => { if(typeof s!=='string'||!s.trim())return null; try { const u = new URL(s, baseUrl); return ['http:','https:'].includes(u.protocol) ? u.href : null; } catch { return null; } };
  const hiddenCache = new Map();
  function hidden(el) {
    if (!el || el.nodeType !== 1) return false;
    if (hiddenCache.has(el)) return hiddenCache.get(el);
    let h = el.hasAttribute('hidden') || el.getAttribute('aria-hidden') === 'true';
    if (rendered && !h) {
      const c = getComputedStyle(el);
      h = c.display === 'none' || c.visibility === 'hidden' || c.visibility === 'collapse';
    } else if (!rendered && !h) {
      h = /(?:display\s*:\s*none|visibility\s*:\s*hidden)/i.test(el.getAttribute('style') || '');
    }
    h = h || hidden(el.parentElement);
    hiddenCache.set(el, h); return h;
  }
  const excluded = 'script,style,template,svg,canvas,nav,header,footer,aside,[role="navigation"],[role="banner"],[role="contentinfo"]';
  function mainText(root) {
    const chunks = [];
    const walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      const p = n.parentElement;
      if (!p || p.closest(excluded) || hidden(p)) continue;
      const t = compact(n.nodeValue); if (t) chunks.push(t);
    }
    return chunks.join(' ');
  }
  const roots = [...doc.querySelectorAll('main,[role="main"],article')];
  const candidates = roots.map(r => ({root:r,text:mainText(r)})).sort((a,b) => b.text.length-a.text.length);
  // A short/empty semantic container must not hide usable text elsewhere in body.
  let selected = candidates[0];
  if (!selected || tokens(selected.text).length < 25) selected = {root:doc.body || doc.documentElement,text:mainText(doc.body || doc.documentElement)};
  const text = selected.text;
  function name(el) {
    const refs = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    const referenced = compact(refs.map(id => doc.getElementById(id)?.textContent || '').join(' '));
    return referenced || compact(el.getAttribute('aria-label')) || compact(el.textContent) ||
      compact([...el.querySelectorAll('img[alt]')].map(i => i.getAttribute('alt')).join(' ')) || compact(el.getAttribute('title'));
  }
  const generic = /^(?:click here|here|read more|learn more|more|details|view more|see more|continue|next|previous|back|go|link)$/i;
  const links = [...doc.querySelectorAll('a[href]')].filter(a => !rendered || !hidden(a)).map(a => {
    const href = a.getAttribute('href') || '';
    return {url:safeUrl(href),href,name: name(a),pdf:/\.pdf(?:[?#]|$)/i.test(href)};
  });
  const httpLinks = links.filter(l => l.url);
  const names = new Map();
  for (const l of httpLinks) {
    if (!l.name) continue;
    const k=l.name.toLowerCase(); if (!names.has(k)) names.set(k,new Set()); names.get(k).add(l.url);
  }
  const linkMetrics = {
    anchor_count:links.length, http_anchor_count:httpLinks.length,
    unique_http_destinations:new Set(httpLinks.map(l=>l.url)).size,
    unnamed_http_anchor_count:httpLinks.filter(l=>!l.name).length,
    generic_named_http_anchor_count:httpLinks.filter(l=>generic.test(l.name)).length,
    repeated_name_multiple_destinations_count:[...names.values()].filter(s=>s.size>1).length,
    pdf_anchor_count:links.filter(l=>l.pdf).length,
    telephone_anchor_count:links.filter(l=>/^tel:/i.test(l.href)).length,
    email_anchor_count:links.filter(l=>/^mailto:/i.test(l.href)).length,
  };
  const headings = [...doc.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(h=>!rendered || !hidden(h));
  let prev = 0, jumps = 0;
  for(const h of headings){const n=Number(h.tagName.slice(1));if(prev && n>prev+1)jumps++;prev=n;}
  const canonicals=[...doc.querySelectorAll('link[rel]')].filter(e=>(e.getAttribute('rel')||'').toLowerCase().split(/\s+/).includes('canonical')).map(e=>({value:e.getAttribute('href'),url:safeUrl(e.getAttribute('href')||'')}));
  const metaRobots=[...doc.querySelectorAll('meta[name]')].filter(e=>/^(?:robots|googlebot|bingbot)$/i.test(e.getAttribute('name')||'')).map(e=>({name:e.getAttribute('name'),content:e.getAttribute('content')||''}));
  const jsonld=[];const objects=[];
  function walk(x,inSchema=false){
    if(Array.isArray(x)){for(const v of x)walk(v,inSchema);return;}
    if(!x||typeof x!=='object')return;
    const own=x['@context'];
    const ctxt=JSON.stringify(own||'');
    const isSchema=inSchema||/https?:\/\/schema\.org\/?/i.test(ctxt);
    objects.push({x,isSchema});
    for(const [k,v] of Object.entries(x))if(k!=='@context')walk(v,isSchema);
  }
  for(const s of doc.querySelectorAll('script[type]')){
    if(!/^application\/ld\+json(?:\s*;.*)?$/i.test((s.getAttribute('type')||'').trim()))continue;
    try{const obj=JSON.parse(s.textContent);const context=JSON.stringify(obj);jsonld.push({valid:true,schema_context:/https?:\/\/schema\.org\/?/i.test(context)});walk(obj);}
    catch(e){jsonld.push({valid:false,error:e.message.slice(0,200)});}
  }
  const typeName=t=>String(t).replace(/^https?:\/\/schema\.org\//,'').replace(/^schema:/,'');
  const typeList=o=>[].concat(o.x['@type']||[]).map(typeName);
  const schemaObjects=objects.filter(o=>o.isSchema);
  const types=[...new Set(schemaObjects.flatMap(typeList))].sort();
  const medicalTypes=new Set(['Hospital','MedicalClinic','Physician','MedicalOrganization','MedicalBusiness']);
  const medical=schemaObjects.filter(o=>typeList(o).some(t=>medicalTypes.has(t)));
  const nonempty=v=>typeof v==='string'?v.trim().length>0:Array.isArray(v)?v.some(nonempty):!!v&&typeof v==='object'?Object.keys(v).length>0:false;
  const contactFields=medical.map(o=>({types:typeList(o),name:nonempty(o.x.name),telephone:nonempty(o.x.telephone),address:nonempty(o.x.address),url:!!safeUrl(o.x.url||''),contactPoint:nonempty(o.x.contactPoint)}));
  const dateEvidence=[];
  for(const o of schemaObjects)for(const k of ['datePublished','dateModified'])if(o.x[k]!=null)dateEvidence.push({source:'jsonld.'+k,value:String(o.x[k]).slice(0,300)});
  for(const e of doc.querySelectorAll('meta[property],meta[name]')){
    const k=(e.getAttribute('property')||e.getAttribute('name')||'').toLowerCase();
    if(['article:published_time','article:modified_time','date','datepublished','datemodified','dc.date','dcterms.modified','dcterms.issued','last-modified'].includes(k))dateEvidence.push({source:'meta.'+k,value:(e.getAttribute('content')||'').slice(0,300)});
  }
  for(const e of doc.querySelectorAll('time[datetime]'))dateEvidence.push({source:'time.datetime',value:(e.getAttribute('datetime')||'').slice(0,300)});
  const validIso = value => {
    const m=value.match(/^(\d{4})-(\d{2})-(\d{2})(?:T.*)?$/);if(!m)return false;
    const d=new Date(Date.UTC(+m[1],+m[2]-1,+m[3]));
    return d.getUTCFullYear()===+m[1]&&d.getUTCMonth()===+m[2]-1&&d.getUTCDate()===+m[3]&&Number.isFinite(Date.parse(value));
  };
  const now=Date.now();
  for(const d of dateEvidence){d.iso_parseable=validIso(d.value);d.future=d.iso_parseable?Date.parse(d.value)>now+86400000:null;}
  const title=compact(doc.title);
  const signals={
    cloudflare:/just a moment|attention required.*cloudflare/i.test(title),
    generic_block:/^(?:access denied|request rejected|pardon our interruption|403 forbidden|forbidden|bot verification|security verification)/i.test(title),
    imperva:/incapsula incident id|powered by imperva/i.test(text.slice(0,6000)),
    captcha:/verify (?:that )?you(?:'re| are) (?:a )?human|performing security verification/i.test(text.slice(0,3000)),
  };
  return {
    title, main_text:text, main_tokens:tokens(text).length, main_selector:selected.root.tagName.toLowerCase()+(selected.root.id?'#'+selected.root.id:''),
    language:doc.documentElement.getAttribute('lang')||null,
    ...linkMetrics,
    heading_count:headings.length,h1_count:headings.filter(h=>h.tagName==='H1').length,
    empty_heading_count:headings.filter(h=>!compact(h.textContent)).length,heading_level_jump_count:jumps,
    canonical_count:canonicals.length,canonical_valid_http_count:canonicals.filter(c=>c.url).length,
    canonical_distinct_valid_count:new Set(canonicals.filter(c=>c.url).map(c=>c.url)).size,
    canonical_cross_origin:canonicals.some(c=>c.url&&new URL(c.url).origin!==new URL(baseUrl).origin),
    jsonld_block_count:jsonld.length,jsonld_parseable_count:jsonld.filter(x=>x.valid).length,
    jsonld_invalid_count:jsonld.filter(x=>!x.valid).length,
    jsonld_schema_context_block_count:jsonld.filter(x=>x.valid&&x.schema_context).length,
    schema_org_types:types,medical_schema_object_count:medical.length,
    medical_schema_name_count:contactFields.filter(x=>x.name).length,
    medical_schema_telephone_count:contactFields.filter(x=>x.telephone).length,
    medical_schema_address_count:contactFields.filter(x=>x.address).length,
    medical_schema_name_telephone_address_count:contactFields.filter(x=>x.name&&x.telephone&&x.address).length,
    schema_contactpoint_object_count:schemaObjects.filter(o=>typeList(o).includes('ContactPoint')).length,
    machine_date_evidence_count:dateEvidence.length,machine_date_iso_count:dateEvidence.filter(d=>d.iso_parseable).length,
    machine_date_future_count:dateEvidence.filter(d=>d.future).length,
    meta_robots_noindex:metaRobots.some(m=>/(?:^|[,\s])(?:noindex|none)(?:$|[,\s])/i.test(m.content)),
    meta_robots_nofollow:metaRobots.some(m=>/(?:^|[,\s])(?:nofollow|none)(?:$|[,\s])/i.test(m.content)),
    challenge_title_or_text:Object.values(signals).some(Boolean),
    evidence:{links,canonicals,jsonld,contact_fields:contactFields,dates:dateEvidence,meta_robots:metaRobots,challenge_signals:signals},
  };
}

export function tokenCoverage(source,target){
  const tok=s=>String(s||'').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
  const a=tok(source),b=tok(target);if(b.length<50)return null;
  const counts=new Map();for(const t of a)counts.set(t,(counts.get(t)||0)+1);
  let covered=0;for(const t of b){if((counts.get(t)||0)>0){covered++;counts.set(t,counts.get(t)-1);}}
  return covered/b.length;
}
