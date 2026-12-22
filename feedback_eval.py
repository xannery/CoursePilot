"""Inject silent SQLite write failures into disposable databases only."""
import json
from agent import Agent, ROOT, connect

def trial(tool, failures, enabled):
    db = connect()
    agent = Agent(db)
    if tool == 'refund':
        q, oid, table, success = 'Верни деньги A-107','A-107','refunds','refunded'
    else:
        q, oid, table, success = 'Выдай сертификат A-105','A-105','certificates','issued'
    key = agent.run(q+' anna.belova@example.com')['confirmation']
    assert key
    attempts = []
    def skip():
        attempts.append(1)
        return int(len(attempts) <= failures)
    db.create_function('skip_write',0,skip)
    db.execute(f"""CREATE TEMP TRIGGER simulate_loss BEFORE INSERT ON {table}
                WHEN skip_write() BEGIN SELECT RAISE(IGNORE); END""")
    if not enabled:
        # Control: report success immediately after SQL, as in the initial version.
        agent._verified = lambda *args: True
    result = agent.run('',key)
    if not enabled:
        result['steps'][-1] = tool + ':unchecked'
    records = db.execute(f'SELECT * FROM {table} WHERE order_id=?',(oid,)).fetchall()
    status = db.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()[0]
    if failures==1:
        ok = (result['code']==success and len(records)==1 and
              (status=='refunded' and records[0]['amount']==7920 if tool=='refund' else status=='paid'))
    else:
        ok = result['code']=='failed' and not records and status=='paid'
    db.close()
    return dict(tool=tool,failures=failures,feedback=enabled,attempts=len(attempts),
                code=result['code'],steps=result['steps'],status=status,records=len(records),ok=ok)

def experiment():
    return [dict(repeat=i,**trial(tool,n,enabled)) for enabled in (False,True)
            for tool in ('refund','certificate') for n in (1,2) for i in range(1,4)]

if __name__=='__main__':
    rows=experiment()
    (ROOT/'feedback.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    for mode in (False,True):
        print('feedback',mode,sum(r['ok'] for r in rows if r['feedback']==mode),'/12')
    assert all(r['ok'] for r in rows if r['feedback'])
