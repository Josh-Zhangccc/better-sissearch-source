import json, os, sys
sys.path.insert(0, '/home/april/repo/connectors/cuhksz-cli')
from siscli.api import Sis
import scrape

SUBJECTS = ['AIE','CSE','ECE','ENG','CHI','ECO','FIN','MGT','PHY','CHE','BIO',
            'GEA','GED','GEC','CSC','STA','MKT','ACC','UGE','PED','MAT']

s = Sis(); s.ensure_session()
rows, got = [], []
for sub in SUBJECTS:
    try:
        r = s.class_search(term=scrape.TERM, subject=sub, open_only=True)
    except Exception as e:
        print(sub, 'ERR', str(e)[:60]); continue
    if not r.get('courses'):
        print(sub, 'skip', (r.get('notice') or '')[:40]); continue
    print(sub, len(r['courses']), flush=True)
    got.append(sub); rows.extend(r['courses'])

courses = scrape.normalise(rows)
out = {"term": scrape.TERM, "count": len(courses), "courses": list(courses.values()),
       "subjects": got}
json.dump(out, open('data/courses.json','w',encoding='utf-8'), ensure_ascii=False)
print('wrote', len(courses), 'courses from', got)
