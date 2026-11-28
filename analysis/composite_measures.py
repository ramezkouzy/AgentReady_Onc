"""Offline measurement helpers for the exploratory four-domain composite."""
import math
import re
from urllib.parse import quote, urlsplit, urlunsplit

WEIGHTS = {
 'access_http':('Access and bot governance',10), 'robots_present':('Access and bot governance',5),
 'retrieval_allowed':('Access and bot governance',5), 'content_signal':('Access and bot governance',5),
 'sitemap':('Machine-readable delivery',5), 'link_header':('Machine-readable delivery',5),
 'markdown':('Machine-readable delivery',10), 'llms_within_ceiling':('Machine-readable delivery',5),
 'ssr_ratio':('Semantic and JS interpretability',10), 'healthcare_jsonld':('Semantic and JS interpretability',8),
 'semantic_controls':('Semantic and JS interpretability',7),
 'canonical':('Protocols and trust signals',5), 'temporal':('Protocols and trust signals',5),
 'protocol':('Protocols and trust signals',10), 'html_efficiency':('Protocols and trust signals',5)}
DOMAINS=list(dict.fromkeys(v[0] for v in WEIGHTS.values()))
RETRIEVAL=['oai-searchbot','claude-user','perplexitybot']
TRAINING=['gptbot','claudebot','ccbot']

def origin(url):
    try:
        p=urlsplit(url or '')
        if p.scheme.lower() not in ['https','http'] or not p.hostname or p.username or p.password or any(c.isspace() for c in p.netloc):return None
        host=p.hostname.lower();port=p.port
        if ':' in host:host='['+host+']'
        if port and (p.scheme.lower(),port) not in [('https',443),('http',80)]:host+=':'+str(port)
        return urlunsplit((p.scheme.lower(),host,'','',''))
    except ValueError:return None

def document_key(url):
    o=origin(url)
    if not o:return None
    p=urlsplit(url);return o+(p.path or '/')+('?' + p.query if p.query else '')

def octets(s):
    unreserved='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~'
    def encoded(m):
        n=int(m[1],16);c=chr(n)
        return c if c in unreserved else '%'+m[1].upper()
    return re.sub(r'%([0-9a-fA-F]{2})',encoded,quote(s,safe="/%*?$:@!&'()+,;=-._~"))

def policy(rules, bot, path):
    """Evaluate archived full processor rules; exact case-insensitive bot groups.

    Prefix URI matching, * and terminal $, longest octet rule, Allow on ties.
    No inference from Cloudflare's root-path effectiveAccess labels.
    """
    groups=[v for k,v in rules.items() if k.lower()==bot.lower()]
    source='named'
    if not groups:groups=[v for k,v in rules.items() if k=='*'];source='wildcard'
    if not groups:return True,'default'
    matches=[];path=octets(path)
    for group in groups:
        for directive in ['allow','disallow']:
            for raw in group.get(directive,[]) or []:
                raw=str(raw).split('#',1)[0].strip()
                if not raw:continue
                p=octets(raw);terminal=p.endswith('$');p=p[:-1] if terminal else p
                pattern='^'+'.*'.join(re.escape(x) for x in p.split('*'))+('$' if terminal else '')
                if re.search(pattern,path):
                    # Percent-encoded octets count once, not as three ASCII characters.
                    specificity=len(re.sub(r'%[0-9A-F]{2}','x',p.replace('*','')).encode('utf-8'))
                    matches.append((specificity,directive=='allow'))
    return (max(matches)[1] if matches else True),source

def tri_and(values):
    if any(x is False or x==0 for x in values if x is not None):return 0.
    return 1. if all(x is not None for x in values) else None

def tri_or(values):
    if any(x is True or x==1 for x in values if x is not None):return 1.
    return 0. if all(x is not None for x in values) else None

def score(values):
    parts={};known=earned=0.
    for domain in DOMAINS:
        cells=[(values.get(k),weight) for k,(name,weight) in WEIGHTS.items() if name==domain]
        den=sum(w for x,w in cells if x is not None)
        total=sum(x*w for x,w in cells if x is not None)
        parts[domain]=dict(observed_points=den,earned_points=total,
                           complete_score=total if den==25 else None,
                           observed_normalized_score=25*total/den if den else None)
        known+=den;earned+=total
    return dict(observed_points=known,earned_points=earned,
                lower_bound=earned,upper_bound=earned+100-known,
                strict_composite=earned if known==100 else None,
                coverage_qualified_composite=sum(v['observed_normalized_score'] for v in parts.values())
                    if all(v['observed_points']>=20 for v in parts.values()) else None,domains=parts)

def check_value(check, expected_origin=None, successful_page=False):
    """No failed fetch is recoded as a missing convention."""
    if not check:return None
    status=check.get('status');fetches=[e for e in check.get('evidence',[]) if e.get('action')=='fetch']
    if expected_origin:
        fetches=[e for e in fetches if origin((e.get('request') or {}).get('url'))==expected_origin]
        if not fetches:return None
    responses=[(e.get('response') or {}).get('status') for e in fetches]
    if status=='pass':
        return 1. if (any(isinstance(s,int) and 200<=s<300 for s in responses) or
                       (not expected_origin and successful_page)) else None
    if status!='fail':return None
    if fetches and any(s is None or s in [401,403,429] or s>=500 for s in responses):return None
    if fetches and all((isinstance(s,int) and (200<=s<300 or s in [404,410])) for s in responses):return 0.
    if not fetches and not expected_origin and successful_page:return 0.
    return None
