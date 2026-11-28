"""Offline structured-markup parsing from archived HTML, using stdlib only.

Explicit schema.org namespaces are resolved without fetching remote contexts.
This reports markup presence and JSON syntax, not ontology/factual validation.
"""
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

VERSION='1.0.0'
MEDICAL={'Hospital','MedicalClinic','Physician','MedicalOrganization','MedicalBusiness'}
VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

def schema_term(value):
    if not isinstance(value,str):return None
    try:u=urlparse(value)
    except ValueError:return None
    if u.scheme in {'http','https'} and u.hostname=='schema.org':
        return u.path.strip('/') or u.fragment or ''
    return None

def context_state(value,parent):
    state={'vocab':parent['vocab'],'prefix':dict(parent['prefix']),'terms':dict(parent['terms'])}
    if value is None:return {'vocab':False,'prefix':{},'terms':{}}
    if isinstance(value,list):
        for v in value:state=context_state(v,state)
    elif isinstance(value,str):
        if schema_term(value)=='':state['vocab']=True
    elif isinstance(value,dict):
        if '@vocab' in value:state['vocab']=schema_term(value['@vocab'])==''
        # Expand namespace prefixes before aliases referencing those prefixes.
        for k,v in value.items():
            uri=v.get('@id') if isinstance(v,dict) else v
            if schema_term(uri)=='':state['prefix'][k]=True
        for k,v in value.items():
            uri=v.get('@id') if isinstance(v,dict) else v
            if k.startswith('@') or not isinstance(uri,str):continue
            t=resolve_term(uri,state)
            if t:state['terms'][k]=t
    return state

def resolve_term(value,state):
    if not isinstance(value,str):return None
    explicit=schema_term(value)
    if explicit is not None:return explicit
    if ':' in value:
        prefix,term=value.split(':',1)
        return term if state['prefix'].get(prefix) else None
    return state['terms'].get(value) or (value if state['vocab'] else None)

def nonempty(value):
    if isinstance(value,str):return bool(value.strip())
    if isinstance(value,list):return any(nonempty(v) for v in value)
    if isinstance(value,dict):return bool(value)
    return False

class MarkupParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[];self.script=None;self.blocks=[];self.micro=[];self.rdfa=[]
    def handle_starttag(self,tag,attributes):
        a=dict(attributes)
        parent=self.stack[-1][1] if self.stack else {'vocab':False,'prefix':{},'terms':{}}
        state={'vocab':parent['vocab'],'prefix':dict(parent['prefix']),'terms':{}}
        if 'vocab' in a:state['vocab']=schema_term(a['vocab'])==''
        for prefix,uri in re.findall(r'([\w-]+):\s+(\S+)',a.get('prefix') or ''):
            if schema_term(uri)=='':state['prefix'][prefix]=True
        for k,v in a.items():
            if k.startswith('xmlns:') and schema_term(v)=='':state['prefix'][k.split(':',1)[1]]=True
        if 'itemscope' in a:
            types=[t for v in (a.get('itemtype') or '').split() if (t:=schema_term(v))]
            if types:self.micro.append(types)
        types=[t for v in (a.get('typeof') or '').split() if (t:=resolve_term(v,state))]
        if types:self.rdfa.append(types)
        if tag=='script' and re.match(r'^application/ld\+json(?:\s*;.*)?$',(a.get('type') or '').strip(),re.I):self.script=[]
        if tag not in VOID:self.stack.append((tag,state))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_data(self,data):
        if self.script is not None:self.script.append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.script is not None:self.blocks.append(''.join(self.script));self.script=None
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:self.stack=self.stack[:i];break

def extract_metadata(document):
    parser=MarkupParser();parser.feed(document)
    if parser.script is not None:parser.blocks.append(''.join(parser.script))
    valid=invalid=contexts=0;types=set();objects=[];block_evidence=[]
    empty={'vocab':False,'prefix':{},'terms':{}}
    for body in parser.blocks:
        try:root=json.loads(body)
        except (json.JSONDecodeError,ValueError,RecursionError) as e:
            invalid+=1;block_evidence.append({'valid_json':False,'error':str(e)[:180]});continue
        valid+=1;had_context=False
        def walk(value,parent):
            nonlocal had_context
            if isinstance(value,list):
                for v in value:walk(v,parent)
                return
            if not isinstance(value,dict):return
            state=context_state(value['@context'],parent) if '@context' in value else parent
            if '@context' in value and (state['vocab'] or state['prefix'] or state['terms']):had_context=True
            terms=value.get('@type',[])
            if isinstance(terms,str):terms=[terms]
            elif not isinstance(terms,list):terms=[]
            resolved=[t for v in terms if (t:=resolve_term(v,state))]
            types.update(resolved)
            if resolved:
                props={}
                for k,v in value.items():
                    if not k.startswith('@') and (term:=resolve_term(k,state)):props[term]=v
                objects.append((resolved,props))
            for k,v in value.items():
                if k!='@context':walk(v,state)
        walk(root,empty)
        contexts+=had_context;block_evidence.append({'valid_json':True,'explicit_schema_context':had_context})
    medical=[(ts,p) for ts,p in objects if MEDICAL.intersection(ts)]
    contact=[{'types':ts,**{k:nonempty(p.get(k)) for k in ['name','telephone','address']}} for ts,p in medical]
    return {
        'jsonld_block_count':len(parser.blocks),'jsonld_parseable_count':valid,'jsonld_invalid_count':invalid,
        'jsonld_schema_context_block_count':contexts,'schema_org_types':sorted(types),
        'medical_schema_object_count':len(medical),
        'medical_schema_name_count':sum(nonempty(p.get('name')) for _,p in medical),
        'medical_schema_telephone_count':sum(nonempty(p.get('telephone')) for _,p in medical),
        'medical_schema_address_count':sum(nonempty(p.get('address')) for _,p in medical),
        'medical_schema_name_telephone_address_count':sum(all(nonempty(p.get(k)) for k in ['name','telephone','address']) for _,p in medical),
        'schema_contactpoint_object_count':sum('ContactPoint' in ts for ts,_ in objects),
        'microdata_schema_scope_count':len(parser.micro),'microdata_schema_types':sorted({t for ts in parser.micro for t in ts}),
        'rdfa_schema_typed_element_count':len(parser.rdfa),'rdfa_schema_types':sorted({t for ts in parser.rdfa for t in ts}),
        'schema_any_format_present':bool(contexts or types or parser.micro or parser.rdfa),
        'evidence':{'blocks':block_evidence,'jsonld_medical_contact_fields':contact,'microdata_types':parser.micro,'rdfa_types':parser.rdfa},
    }
