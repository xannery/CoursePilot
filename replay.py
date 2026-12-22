"""Replay only recorded tool selections. No new model calls or latency measurements."""
import json
from unittest.mock import patch
from agent import ROOT
from evaluate import cases, run

def replay():
    rows = [json.loads(line) for line in (ROOT/'baseline.jsonl').read_text().splitlines()]
    assert len(rows)==len(cases)*3
    assert {(r['case'],r['repeat']) for r in rows}=={(i,j) for i in range(1,len(cases)+1) for j in (1,2,3)}
    changes=[]
    for row in rows:
        turn=row['turns'][0]
        routes=[s.split(':')[1] for s in turn['steps'] if s.startswith('route:')]
        with patch('agent.route',side_effect=[(r,0) for r in routes]) as mock:
            result=run(*cases[row['case']-1],'replay')
            assert mock.call_count==len(routes)
        changes.append(dict(case=row['case'],repeat=row['repeat'],before=row['ok'],
                            after=result['ok'],steps=result['turns'][0]['steps']))
    return changes

if __name__=='__main__':
    data=replay()
    (ROOT/'replay.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in data))
    print('Before',sum(r['before'] for r in data),'after',sum(r['after'] for r in data),'of',len(data))
    print('Failed cases', sorted({r['case'] for r in data if not r['after']}))
