"""Refresh the exported-file manifest, rejecting credential files and token patterns."""
import gzip,hashlib,io,json,re,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
paths=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0')
patterns=[rb'cfat_[A-Za-z0-9_-]{20,}',rb'gh[pousr]_[A-Za-z0-9]{20,}',rb'github_pat_[A-Za-z0-9_]{20,}',rb'AKIA[A-Z0-9]{16}',rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',rb'Bearer [A-Za-z0-9_.-]{25,}']
files={};violations=[]
for name in sorted(set(paths)-{'','manifest.json'}):
 p=ROOT/name
 assert p.is_file() and not p.is_symlink(),name
 assert not any(s in name.lower() for s in ['credentials.json','.pem','.key']),name
 b=p.read_bytes();assert len(b)<90*1024*1024,(name,'Git file size')
 payloads=[b]
 if name.endswith('.gz'):payloads.append(gzip.decompress(b))
 if name.endswith('.xlsx'):
  with zipfile.ZipFile(io.BytesIO(b)) as z:payloads.extend(z.read(n) for n in z.namelist() if n.endswith('.xml'))
 if any(re.search(pattern,x) for pattern in patterns for x in payloads):violations.append(name)
 files[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
assert not violations,('potential_secret_files',violations)
manifest={'snapshot_date':'2026-11-28','snapshot':'completed composite recovery supplement; original baseline retained','raw_archives_included':False,'credentials_included':False,'redacted_direct_transport_records_included':True,'files':files}
(ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'files':len(files),'bytes':sum(x['bytes'] for x in files.values()),'token_pattern_matches':0,'max_file_bytes':max(x['bytes'] for x in files.values())},indent=2))
