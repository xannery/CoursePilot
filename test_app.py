from fastapi.testclient import TestClient
from app import app
from agent import connect
from evaluate import cases,run

def test_all():
    for c in cases:
        assert run(*c,None)['ok'],c

def test_web(tmp_path,monkeypatch):
    path=tmp_path/'test.db'
    monkeypatch.setenv('SHOP_DB',str(path))
    monkeypatch.delenv('MODEL',raising=False)
    c=TestClient(app)
    assert c.get('/').status_code==200
    def send(**kw):
        return c.post('/chat',json=kw).json()
    q='Верни деньги A-107 anna.belova@example.com'
    key=send(text=q)['confirmation']
    send(cancel=True)
    assert send(confirmation=key)['code']=='invalid'
    key=send(text=q)['confirmation']
    assert TestClient(app).post('/chat',json={'confirmation':key}).json()['code']=='invalid'
    assert send(confirmation=key)['code']=='refunded'
    assert send(confirmation=key)['code']=='invalid'
    assert send(text=q)['code']=='unpaid'
    assert connect(path).execute("select amount from refunds where order_id='A-107'").fetchall()[0][0]==7920

def test_paraphrase():
    from agent import Agent
    a=Agent(connect())
    assert a.run('Хочу деньги обратно A-107 anna.belova@example.com')['code']=='confirm'

def test_route_validation():
    from agent import validate_route
    assert validate_route('какие условия возврата?',None,'refund')=='docs'
    assert validate_route('как оформить сертификат?',None,'certificate')=='docs'
    assert validate_route('проверь статус а-200','A-200','support')=='orders'
    assert validate_route('сколько пройдено по а-200','A-200','docs')=='orders'
    assert validate_route('оформи возврат а-200','A-200','refund')=='refund'

def test_feedback():
    from feedback_eval import experiment
    for row in experiment():
        assert row['ok']==row['feedback']
        assert row['attempts']==1+int(row['feedback'])
        assert len(row['steps'])<=4
