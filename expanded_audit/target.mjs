/** Preserve supplied path/query/fragment; origin audits alone add a root slash. */
export const targetId=site=>site.page_id||site.origin_id;
export function targetUrl(site){
 const value=site.target_url??(site.website+'/');
 const u=new URL(value);
 if(!['http:','https:'].includes(u.protocol)||u.username||u.password)throw Error('unsupported_target_url');
 return u.href;
}
export function rateKeys(site){
 if(site.url_eligible===false)return ['invalid:'+targetId(site)];
 let host;try{host=new URL(targetUrl(site)).hostname.toLowerCase();}catch{return ['invalid:'+targetId(site)];}
 return [...new Set(['host:'+host,...(site.domain_site_ids||[]).map(x=>'mapped-domain:'+x)])].sort();
}
