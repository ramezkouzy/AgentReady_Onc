"""Compact local status; does not submit or retrieve scans."""
import json
import sys
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
BASE=Path(__file__).resolve().parent
status={'checked_utc':datetime.now(timezone.utc).isoformat()}
for tool,name in [('technical','pages_full_v2'),('lighthouse','lighthouse_pages_delta_v1'),('cloudflare','cloudflare_pages_delta_v6')]:
    run=BASE/'runs'/name;manifest=json.loads((run/'manifest.json').read_text());frame=json.loads((run/'frame.json').read_text())
    records={f.stem:json.loads(f.read_text()) for f in (run/'sites').glob('*.json')}
    status[tool]={'targets_with_outcomes':len(records),'target_frame_rows':len(frame),'finished':bool(manifest.get('finished_utc')) and len(records)==len(frame) and not manifest.get('api_blocked'),
        'states':dict(Counter(r.get('state') if tool!='technical' else r.get('browser',{}).get('state') for r in records.values()))}
    if tool=='cloudflare':
        status[tool]['api_blocked']=bool(manifest.get('api_blocked'))
        accepted=[json.loads(f.read_text()) for f in (run/'submissions').glob('p-*.json')]
        status[tool]['accepted_unique_scan_ids']=len({r['uuid'] for r in accepted})
        pending=[r for r in accepted if r['page_id'] not in records]
        status[tool]['accepted_awaiting_results']=len(pending)
        status[tool]['oldest_pending_minutes']=round(max([(datetime.now(timezone.utc)-datetime.fromisoformat(r['submitted_utc'].replace('Z','+00:00'))).total_seconds()/60 for r in pending],default=0),1)
        status[tool]['unsubmitted_request_targets']=len(frame)-len(accepted)-sum(r.get('state') in ['api_url_rejected','api_submission_uncertain'] for r in records.values())
if '--compact' in sys.argv:
    finalize=BASE.parent/'outputs/listed_url_audit/finalization.json'
    stage=json.loads(finalize.read_text()).get('stage') if finalize.exists() else 'not_started'
    print(json.dumps({'utc':status['checked_utc'],'lighthouse':str(status['lighthouse']['targets_with_outcomes'])+'/685','cloudflare_outcomes':str(status['cloudflare']['targets_with_outcomes'])+'/720','accepted':status['cloudflare']['accepted_unique_scan_ids'],'unsubmitted':status['cloudflare']['unsubmitted_request_targets'],'pending':status['cloudflare']['accepted_awaiting_results'],'oldest_pending_min':status['cloudflare']['oldest_pending_minutes'],'api_blocked':status['cloudflare']['api_blocked'],'collection_finished':status['lighthouse']['finished'] and status['cloudflare']['finished'],'finalization':stage}))
else:print(json.dumps(status,indent=2))
