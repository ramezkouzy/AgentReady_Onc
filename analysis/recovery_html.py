"""Shared HTML helpers preserved from the baseline extractor; no network calls."""
import re
from dateutil.parser import parse as parse_date
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import json
import sys
from pathlib import Path
from lxml import html as lxml_html
from composite_measures import document_key
from recovery_resources import HEALTHCARE_TYPES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'expanded_audit'))
from metadata import extract_metadata


def measure_site(site, directory, files=None):
    """Re-extract only interpretable physical observations; return values and auxiliaries."""
    files = files if files is not None else {}
    values = {}; extra = {}; h = site.get('http') or {}; b = site.get('browser') or {}

    def archive(ref):
        if not ref: return None
        p = Path(directory) / ref['path']; raw = p.read_bytes()
        files[str(p)] = hashlib.sha256(raw).hexdigest()
        body = gzip.decompress(raw)
        assert hashlib.sha256(body).hexdigest() == ref['sha256'], str(p)
        return body

    status = h.get('status'); state = h.get('state')
    for observed_client in [h,b]:
      if observed_client.get('state') == 'measured':
        try:
            modified = (observed_client.get('headers') or {}).get('last-modified')
            if modified and parsedate_to_datetime(modified): values['temporal'] = 1.
        except (ValueError, TypeError, OverflowError): pass
    if status is not None:
        if status != 200 or state in {'measured','non_html','challenge_signature'}:
            values['access_http'] = float(status == 200 and state != 'challenge_signature')
    he = revidence = None
    if state == 'measured' and h.get('http_evidence') and h.get('archive'):
        he = json.loads(archive(h['http_evidence'])); body = archive(h['archive'])
        if body:
            values['html_efficiency'] = min(1., len(he['main_text'].encode('utf-8')) / len(body))
            extra.update(raw_main_text_characters=len(he['main_text']), page_html_kb=len(body)/1024,
                         estimated_html_tokens=(len(body)+3)//4)
    if b.get('state') == 'measured' and b.get('rendered_evidence') and b.get('rendered_archive'):
        revidence = json.loads(archive(b['rendered_evidence'])); body = archive(b['rendered_archive'])
        soup = lxml_html.fromstring(body.decode('utf-8', errors='replace'))
        main = len([e for e in soup.xpath('//main|//*[@role="main"]') if not hidden(e)])
        nav = len([e for e in soup.xpath('//nav|//*[@role="navigation"]') if not hidden(e)])
        n, labels = controls(soup); fraction = labels/n if n else 1.
        values['semantic_controls'] = (float(main > 0)+float(nav > 0)+float(revidence['h1_count'] == 1)+fraction)/4
        metadata = extract_metadata(body.decode('utf-8', errors='replace'))
        values['healthcare_jsonld'] = float(bool(set(metadata['schema_org_types']) & HEALTHCARE_TYPES))
        values['canonical'] = float(revidence['canonical_valid_http_count'] > 0)
        values['temporal'] = float(values.get('temporal')==1 or temporal(h, revidence, soup)==1)
        extra.update(main_landmarks=main, nav_landmarks=nav, eligible_controls=n,
                     labeled_controls=labels, control_label_fraction=fraction,
                     webmcp_toolname=float(any(e.get('toolname','').strip() for e in soup.xpath('//*[@toolname]'))),
                     rendered_main_text_characters=len(revidence['main_text']),
                     any_schema_markup=float(metadata['schema_any_format_present']))
        if he and document_key(h.get('url')) == document_key(b.get('url')) and revidence['main_tokens'] >= 50:
            values['ssr_ratio'] = min(1., len(he['main_text'])/len(revidence['main_text']))
        if b.get('initial_evidence') and revidence['main_tokens'] >= 50:
            initial = json.loads(archive(b['initial_evidence']))
            extra['same_navigation_ssr_ratio'] = min(1., len(initial['main_text'])/len(revidence['main_text']))
    return values, extra
def hidden(el):
    for p in [el,*list(el.iterancestors())]:
        if 'hidden' in p.attrib or p.get('aria-hidden','').lower()=='true' or re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',p.get('style',''),re.I):return True
    return False

def controls(soup):
    text=lambda e:' '.join(e.itertext()).strip()
    ids={e.get('id'):e for e in soup.xpath('//*[@id]')}
    labels={}
    for e in soup.xpath('//label[@for]'):labels[e.get('for')]=labels.get(e.get('for'),False) or bool(text(e))
    elements=[e for e in soup.xpath('//input|//button|//select|//textarea') if e.get('type','').lower()!='hidden' and not hidden(e)]
    labeled=0
    for e in elements:
        refs=e.get('aria-labelledby','').split()
        aria=bool(e.get('aria-label','').strip() or any(i in ids and text(ids[i]) for i in refs))
        label=labels.get(e.get('id'),False) or any(p.tag=='label' and bool(text(p)) for p in e.iterancestors())
        native=bool(e.tag=='button' and (text(e) or any(i.get('alt','').strip() for i in e.xpath('.//img[@alt]'))))
        native=native or (e.tag=='input' and e.get('type','').lower() in ['submit','reset','button'] and bool(e.get('value','').strip()))
        native=native or (e.tag=='input' and e.get('type','').lower()=='image' and bool(e.get('alt','').strip()))
        labeled+=bool(aria or label or native)
    return len(elements),labeled

def valid_date(s):
    if not s:return False
    try:
        d=parse_date(s,fuzzy=False);return 1900<=d.year<=2100
    except (ValueError,TypeError,OverflowError):return False

def temporal(http,rendered,soup):
    last=(http.get('headers') or {}).get('last-modified')
    try:header=bool(last and parsedate_to_datetime(last))
    except (ValueError,TypeError,OverflowError):header=False
    dates=(rendered.get('evidence') or {}).get('dates') or []
    modified=any(x.get('source')=='jsonld.dateModified' and x.get('iso_parseable') for x in dates)
    times=any(valid_date(x.get('datetime')) for x in soup.xpath('//time[@datetime]') if not hidden(x) and
              (x.get('itemprop')=='dateModified' or re.search('updated|modified|reviewed',' '.join(x.getparent().itertext()),re.I)))
    text=rendered.get('main_text','')
    candidates=re.findall(r'(?:last\s+updated|updated|last\s+modified|reviewed)\s*[:\-]?\s*((?:[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})|(?:\d{4}-\d{2}-\d{2})|(?:\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}))',text,re.I)
    return float(header or modified or times or any(valid_date(x) for x in candidates))
