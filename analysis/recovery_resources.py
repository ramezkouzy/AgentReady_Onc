"""Frozen supplement validators. Unknown transport/access is never feature absence."""
import gzip
import io
import json
import math
import re
from urllib.parse import urljoin, urlsplit
from lxml import etree
from composite_measures import origin, document_key, policy, RETRIEVAL, tri_and, tri_or

VERSION = 'composite-recovery-1.0'
PROTOCOL_PATHS = {
    'mcp': ['/.well-known/mcp/server-card.json', '/.well-known/mcp/server-cards.json', '/.well-known/mcp.json'],
    'api_catalog': ['/.well-known/api-catalog'],
    'oauth': ['/.well-known/oauth-authorization-server', '/.well-known/openid-configuration'],
    'protected_resource': ['/.well-known/oauth-protected-resource'],
}
SITEMAP_PATHS = ['/sitemap.xml', '/sitemap_index.xml', '/sitemap-index.xml', '/sitemap.xml.gz']
LINK_RELS = {'alternate', 'api-catalog', 'describedby', 'service-desc', 'service-doc',
             'mcp', 'oauth-protected-resource', 'https://api.w.org/'}
HEALTHCARE_TYPES = {'Hospital','MedicalOrganization','Physician','FAQPage','Organization','MedicalClinic','MedicalBusiness'}


def parse_robots(body):
    """Combine repeated user-agent groups; retain empty files and Sitemap directives."""
    text = body.decode('utf-8-sig', errors='replace') if isinstance(body, bytes) else body
    if re.search(r'^\s*(?:<!doctype\s+html|<html(?:\s|>))', text[:4096], re.I):
        return None
    rules = {}; agents = []; has_directive = False; sitemaps = []; signals = []
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if ':' not in line:
            continue
        key, value = line.split(':', 1); key = key.strip().lower(); value = value.strip()
        if key == 'user-agent':
            if has_directive:
                agents = []; has_directive = False
            agents.append(value)
            rules.setdefault(value, {'allow': [], 'disallow': []})
        elif key in {'allow', 'disallow'} and agents:
            has_directive = True
            for agent in agents:
                rules[agent][key].append(value)
        elif key == 'sitemap' and value:
            sitemaps.append(value)
        elif key == 'content-signal' and value:
            signals.append(value)
    return {'rules': rules, 'sitemaps': list(dict.fromkeys(sitemaps)), 'content_signals': signals}


def parse_links(header, base):
    # Commas inside <URI> or quoted parameter values are not field separators.
    items = []; start = 0; quoted = angled = escaped = False
    for i, c in enumerate(header or ''):
        if escaped:
            escaped = False; continue
        if c == '\\' and quoted:
            escaped = True; continue
        if c == '"': quoted = not quoted
        elif c == '<' and not quoted: angled = True
        elif c == '>' and not quoted: angled = False
        elif c == ',' and not quoted and not angled:
            items.append(header[start:i]); start = i + 1
    items.append((header or '')[start:])
    links = []
    for item in items:
        match = re.match(r'\s*<([^>]+)>(.*)', item)
        if not match: continue
        target = urljoin(base, match[1]); rel = re.search(r';\s*rel\s*=\s*(?:"([^"]*)"|([^;\s]+))', match[2], re.I)
        if origin(target) and rel:
            links.append({'href': target, 'rels': (rel[1] or rel[2]).lower().split()})
    return links


def known_response(status):
    return isinstance(status, int) and (200 <= status < 300 or status in {404, 410})


def resource_value(kind, status, headers, body, requested, final, truncated=False):
    """Return (value, reason, parsed evidence). Zero is local to the tested endpoint."""
    headers = {k.lower(): v for k, v in headers.items()}
    if status in {404, 410} and kind in {'link', 'markdown'}:
        return None, 'target_document_unavailable', {}
    if status in {404, 410}:
        return 0., 'confirmed_endpoint_absent', {}
    if kind == 'markdown' and status == 406:
        return 0., 'markdown_not_acceptable', {}
    if not isinstance(status, int) or not 200 <= status < 300:
        return None, f'unresolved_http_{status}', {}
    if re.search('challenge', headers.get('cf-mitigated', ''), re.I):
        return None, 'challenge_response', {}
    content_type = headers.get('content-type', '').split(';')[0].strip().lower()
    prefix = body[:16384].decode('utf-8', errors='replace')
    is_html = content_type in {'text/html','application/xhtml+xml'} or bool(re.search(r'^\s*(?:<!doctype\s+html|<html(?:\s|>))', prefix, re.I))
    if is_html and re.search(r'<title[^>]*>\s*(?:just a moment|access denied|robot check|attention required)|/cdn-cgi/challenge-platform/|verify (?:that )?you are human|checking your browser', prefix, re.I):
        return None, 'html_challenge_or_denial', {}
    if re.search(r'^\s*(?:access denied|forbidden|unauthorized|request blocked)(?:\s*[.!<\r\n]|\s*$)', prefix, re.I):
        return None, 'error_body_with_2xx_status', {}
    if kind == 'link':
        links = parse_links(headers.get('link', ''), final)
        return float(any(LINK_RELS.intersection(x['rels']) for x in links)), 'parsed_target_link_header', {'links': links}
    if kind == 'markdown':
        return float(content_type == 'text/markdown'), 'negotiated_content_type', {'content_type': content_type}
    if truncated:
        return None, 'body_exceeds_frozen_limit', {}
    if kind in {'robots', 'llms'} and status == 204:
        return 0., 'empty_resource_204', {}
    text = body.decode('utf-8-sig', errors='replace')
    html = bool(re.search(r'^\s*(?:<!doctype\s+html|<html(?:\s|>))', text[:4096], re.I)) or content_type in {'text/html','application/xhtml+xml'}
    if kind == 'robots':
        if html: return None, 'robots_html_soft404_not_parseable_policy', {}
        parsed = parse_robots(body)
        if parsed is None: return None, 'robots_not_parseable', {}
        # Text/plain or a text-like body with recognized directives, or an empty body.
        if content_type != 'text/plain' and text.strip() and not re.search(r'^\s*(?:user-agent|allow|disallow|sitemap|content-signal)\s*:', text, re.M|re.I):
            return None, 'robots_unrecognized_representation', {}
        return 1., 'full_robots_text_parsed', parsed
    if kind == 'llms':
        if html: return 0., 'html_is_not_llms_text', {}
        if content_type and not (content_type.startswith('text/') or content_type in {'application/octet-stream','application/markdown'}):
            return 0., 'nontext_llms_representation', {}
        tokens = math.ceil(len(body)/4)
        return float(bool(text.strip()) and tokens <= 32768), 'full_text_estimated_token_ceiling', {'estimated_tokens': tokens, 'bytes': len(body)}
    if kind == 'sitemap':
        if html: return 0., 'html_is_not_xml_sitemap', {}
        try:
            if body[:2] == b'\x1f\x8b':
                with gzip.GzipFile(fileobj=io.BytesIO(body)) as z:
                    xml_body = z.read(10*1024*1024+1)
            else: xml_body = body
            if len(xml_body) > 10*1024*1024: return None, 'expanded_xml_over_limit', {}
            tree = etree.fromstring(xml_body, parser=etree.XMLParser(resolve_entities=False, no_network=True))
            root = etree.QName(tree.tag)
            valid = root.localname in {'urlset','sitemapindex'} and root.namespace == 'http://www.sitemaps.org/schemas/sitemap/0.9'
            return float(valid), 'xml_sitemap_structure', {'root': str(root), 'entries': len(tree)}
        except (ValueError, etree.XMLSyntaxError, OSError, EOFError):
            return 0., 'not_parseable_xml_sitemap', {}
    if html: return 0., 'html_is_not_protocol_json', {}
    try: data = json.loads(text)
    except (ValueError, RecursionError): return 0., 'not_parseable_protocol_json', {}
    if isinstance(data,dict) and any(k in data for k in ['error','errors']):
        if re.search(r'unauthori[sz]ed|forbidden|access.?denied|rate.?limit|captcha|challenge', json.dumps(data), re.I):
            return None, 'protocol_json_access_error_with_2xx', {}
    valid = False
    if kind == 'api_catalog':
        valid = isinstance(data,dict) and isinstance(data.get('linkset'),list) and any(isinstance(x,dict) and isinstance(x.get('anchor'),str) for x in data['linkset'])
    elif kind == 'oauth':
        valid = isinstance(data,dict) and bool(origin(data.get('issuer'))) and any(origin(data.get(x)) for x in ['authorization_endpoint','token_endpoint','jwks_uri'])
    elif kind == 'protected_resource':
        valid = isinstance(data,dict) and bool(origin(data.get('resource')))
    elif kind == 'mcp':
        cards = data if isinstance(data,list) else data.get('servers', [data]) if isinstance(data,dict) else []
        for card in cards:
            if not isinstance(card,dict): continue
            info = card.get('serverInfo') or card
            named = isinstance(info,dict) and isinstance(info.get('name'),str) and bool(info['name'].strip())
            endpoint = card.get('transport') or card.get('transports') or card.get('remotes') or card.get('endpoint') or card.get('url')
            valid |= bool(named and endpoint)
    return float(valid), 'minimal_protocol_structure' if valid else 'json_lacks_required_protocol_structure', {'json_top_level': type(data).__name__}


def provider_value(check, expected_origin=None, page_document=None, successful_page=False):
    """Preserve provider assertions, but never interpret an explicit denied fetch as absence."""
    if not check: return None, 'no_check'
    status = check.get('status'); message = check.get('message') or ''
    fetches = [e for e in check.get('evidence',[]) if e.get('action') == 'fetch']
    if expected_origin:
        fetches = [e for e in fetches if origin((e.get('request') or {}).get('url')) == expected_origin]
    if page_document:
        fetches = [e for e in fetches if document_key((e.get('request') or {}).get('url')) == page_document]
    responses = [(e.get('response') or {}).get('status') for e in fetches]
    if status == 'pass' and any(isinstance(s,int) and 200 <= s < 300 for s in responses):
        return 1., 'provider_check_with_matching_2xx_fetch'
    if status == 'fail' and responses and all(known_response(s) for s in responses):
        return 0., 'provider_negative_with_matching_definitive_fetches'
    # Legacy Markdown summaries have no request evidence. Their use is explicit,
    # conditional on a successful, aligned main document, and separate in provenance.
    if not expected_origin and not fetches and successful_page and page_document:
        if message == 'Site supports Markdown for Agents' and status == 'pass':
            return 1., 'legacy_provider_markdown_summary_without_raw_fetch'
        if message == 'Site does not support Markdown for Agents' and status == 'fail':
            return 0., 'legacy_provider_markdown_summary_without_raw_fetch'
        if 'status 406' in message and status == 'fail':
            return 0., 'legacy_provider_markdown_406_summary'
    return None, 'provider_fetch_or_scope_inconclusive'
