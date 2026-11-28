"""Descriptive scientific figure; does not assign readiness grades."""
import csv
import json
import os
import sys
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/agentready-matplotlib')
os.environ.setdefault('XDG_CACHE_HOME','/private/tmp/agentready-cache')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

run=Path(sys.argv[1]).resolve()
s=json.loads((run/'summary.json').read_text())
with (run/'website_metrics.csv').open(newline='') as f:rows=list(csv.DictReader(f))
x=[float(r['new.initial_html_token_coverage']) for r in rows if r.get('new.initial_html_token_coverage') not in [None,'']]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,(a,b)=plt.subplots(1,2,figsize=(12,5.5),gridspec_kw={'width_ratios':[1,1.3]})
fig.suptitle('Content exposure and machine-readable metadata on cancer-care websites',x=.045,ha='left',fontsize=15,fontweight='bold')
bins=[0,.25,.5,.75,.9,1.000001];counts,_=np.histogram(x,bins=bins)
a.bar(range(5),counts/max(1,len(x))*100,color='#387c91',width=.68)
for i,c in enumerate(counts):a.text(i,c/max(1,len(x))*100+1.4,str(c),ha='center',fontsize=9)
a.set_xticks(range(5),['<25%','25–49%','50–74%','75–89%','90–100%'])
a.set_ylim(0,max(20,max(counts)/max(1,len(x))*100+12));a.set_ylabel('Percent of eligible paired observations')
a.set_xlabel('Rendered main-text tokens covered by initial HTML')
a.set_title(f'Same browser navigation; n = {len(x)}',loc='left',fontsize=11)
labels={
 'Schema.org markup in JSON-LD, microdata or RDFa':'Any schema.org markup',
 'Medical entity in schema.org JSON-LD':'Medical entity in JSON-LD',
 'Medical entity exposing name, telephone and address':'Name, phone and address in medical JSON-LD',
 'Syntactically valid HTTP(S) canonical':'Syntactically valid canonical URL',
 'At least one parseable machine-readable date':'Parseable machine-readable date',
}
items=[r for r in s['headline_components'] if r['measure'] in labels]
ys=list(range(len(items)))[::-1]
b.barh(ys,[r['percent'] or 0 for r in items],color=['#387c91','#387c91','#387c91','#71818d','#71818d'],height=.6)
b.set_yticks(ys,[labels[r['measure']] for r in items]);b.set_xlim(0,118)
for y,r in zip(ys,items):b.text((r['percent'] or 0)+1,y,f"{r['n']}/{r['denominator']}",va='center',fontsize=9)
b.set_xlabel('Percent of measured browser HTML pages');b.set_title('Observed metadata presence',loc='left',fontsize=11)
fig.text(.045,.065,f"New exploratory scan: {s['completed_origins']}/{s['target_origins']} origins attempted. No task-discovery or agent-performance trial.",fontsize=9,color='#536070')
fig.text(.045,.025,'Coverage is an extraction proxy with ≥50 rendered tokens. Cut points are descriptive. Metadata presence does not establish accuracy or readiness.',fontsize=8,color='#536070')
fig.subplots_adjust(left=.07,right=.965,top=.82,bottom=.25,wspace=.92)
fig.savefig(run/'new_measurements.png',dpi=200,facecolor='white')
fig.savefig(run/'new_measurements.svg',facecolor='white')
