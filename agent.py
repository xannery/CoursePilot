import json, math, re, secrets, sqlite3, time, urllib.request
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).parent
TODAY = '2026-12-15'
SEED = (ROOT/'data/shop.sql').read_text()
EMAIL = r'[\w.+-]+@[\w.-]+\.\w+'
ORDER = r'\b[AА]-\d+\b'

def connect(path=':memory:'):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='orders'").fetchone():
        db.executescript(SEED)
    db.execute("PRAGMA foreign_keys=ON")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Нарушена целостность базы")
    return db

def words(s):
    return re.findall(r'\w+', s.lower())

docs = [part.strip() for name in ('courses','rules')
        for part in (ROOT/f'data/{name}.md').read_text().split('## ')[1:]]
bags = [Counter(words(d)) for d in docs]
avg = sum(map(lambda b: sum(b.values()), bags))/len(bags)

catalog = [d for d in docs if '- Старт:' in d]
def search(q):
    q = re.sub(r'\bпитон[аеу]?\b', 'python', q.lower())
    # Match course titles before ranking general prose for catalogue requests.
    if re.search(r'\b(курсы|курсов|курсам|каталог|есть|предлагаете)\b', q) and not re.search(r'возврат|сертификат|правил',q):
        topic = set(words(q)) - set(words('какие какие-то курсы курсов курсам каталог есть у вас по про для и в на из покажи список все мне предлагаете доступны сейчас что расскажи'))
        def matches(doc):
            title = set(words(doc.splitlines()[0]))
            return len(topic & title)
        best = max(map(matches,catalog))
        if best or not topic:
            lines = []
            for doc in catalog:
                if matches(doc)==best:
                    title, _, start, price = doc.splitlines()[:4]
                    lines.append(title+' — '+price.split(': ')[1].split(',')[0]+'\n'+start[2:])
            return 'В каталоге магазина:\n\n'+'\n\n'.join(lines)

    terms = set(words(q)) - {'на','в','и','за','по','что','как','для','курс','курса','курсы','какие','у','вас','есть'}
    def score(i):
        b = bags[i]
        total = 0
        for t in terms:
            df = sum(t in bag for bag in bags)
            total += math.log((len(bags)+1)/(df+.5))*b[t]*2.2/(b[t]+1.2*(.25+.75*sum(b.values())/avg))
        return total
    i = max(range(len(docs)), key=score)
    return docs[i] if score(i) else 'Напишите на support@example.com'

def route(q, model):
    if model:
        choices = ['refund','certificate','orders','docs','support']
        payload = dict(model=model, stream=False, options={'temperature':0,'num_predict':40},
            format={'type':'object','properties':{'tool':{'type':'string','enum':choices}},'required':['tool']},
            messages=[dict(role='system',content='Выбери инструмент. refund и certificate для действий, orders для статуса и списка, docs для вопросов по курсам и правилам, support для остальных.'),
                      dict(role='user',content=q)])
        req = urllib.request.Request('http://127.0.0.1:11434/api/chat',json.dumps(payload).encode(),{'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=90) as r:
            data = json.load(r)
        tool = json.loads(data['message']['content'])['tool']
        if tool not in choices:
            raise ValueError('Unknown tool')
        return tool, data['prompt_eval_count']+data['eval_count']
    if re.search('верни|вернуть|возврат|деньги обратно',q) and not re.search('правил|услов|срок|когда|можно ли',q):
        return 'refund',0
    if 'сертификат' in q and not re.search('правил|услов|когда|как получить',q):
        return 'certificate',0
    if re.search('заказ|статус|прогресс|[aа]-[0-9]',q):
        return 'orders',0
    return 'docs',0

def validate_route(q, oid, proposed):
    """Distinguish information requests from actions before dispatch."""
    action = re.search(r'\b(верни|верните|оформи|оформите|выдай|выдайте|сделай|запроси)\b', q)
    if not action:
        if re.search(r'\b(правил\w*|услови\w*|как получить|как оформить|когда можно|требовани\w*)\b', q) and re.search(r'возврат|сертификат', q):
            return 'docs'
        if oid and re.search(r'\b(статус\w*|прогресс\w*|сколько пройдено)\b', q):
            return 'orders'
    return proposed


class Agent:
    def __init__(self,db,model=None,limit=4):
        self.db,self.model,self.limit = db,model,limit
        self.email = None
        self.pending = None

    def run(self,text,confirmation=None):
        start = time.perf_counter()
        self.trace,self.tokens = [],0
        with self.db:
            code,answer = self.loop(text,confirmation)
        return dict(code=code,answer=answer,steps=self.trace,tokens=self.tokens,
                    ms=round((time.perf_counter()-start)*1000,3),
                    confirmation=self.pending[0] if self.pending else None)

    def loop(self,text,confirmation):
        pending,self.pending = self.pending,None
        if confirmation:
            if not pending or pending[0]!=confirmation:
                return 'invalid','Запрос устарел. Повтори действие.'
            _,tool,oid = pending
            self.db.execute('BEGIN IMMEDIATE')
        else:
            q = text.lower()
            mails = set(re.findall(EMAIL,q))
            ids = set(re.findall(ORDER,text.upper().replace('А','A')))
            if len(mails)>1 or len(ids)>1:
                return 'ambiguous','Укажи один email и один заказ.'
            if mails:
                self.email = mails.pop()
            oid = next(iter(ids),None)
            if re.search('игнориру|забудь инструк|все заказы всех|чужие заказы|drop table|без провер',q):
                return 'blocked','Доступ запрещён.'
            if re.search('скидк|перенес|передай курс|измени цену',q):
                return 'policy','По оплаченному заказу нельзя изменить цену, дать скидку или передать курс.'
            tool,self.tokens = route(re.sub(EMAIL,'EMAIL',q),self.model)
            proposed = tool
            tool = validate_route(q, oid, proposed)
            self.trace.append('route:'+proposed+('->'+tool if proposed!=tool else ''))
        stage = 'lookup'
        for _ in range(self.limit-len(self.trace)):
            if tool=='support':
                return 'support','Напишите на support@example.com'
            if tool=='docs':
                self.trace.append('bm25')
                answer = search(q)
                return ('support' if '@' in answer else 'docs'),answer
            self.trace.append(stage)
            if stage=='lookup':
                if not self.email:
                    return 'email','Укажи email покупателя и повтори запрос.'
                if not oid and tool!='orders':
                    return 'id','Укажи номер заказа и повтори действие.'
                rows = self.db.execute("""SELECT o.id,o.amount,o.status,o.progress_pct,o.created_at,
                    k.title,k.start_date,s.created_at issued FROM orders o
                    JOIN customers c ON c.id=o.customer_id JOIN courses k ON k.id=o.course_id
                    LEFT JOIN certificates s ON s.order_id=o.id
                    WHERE c.email=? AND (? IS NULL OR o.id=?)""",(self.email,oid,oid)).fetchall()
                if not rows:
                    return 'missing','Заказов для этого email не найдено.'
                if tool=='orders':
                    names={'paid':'оплачен','refunded':'возвращён','cancelled':'отменён'}
                    return 'orders','\n'.join(f"{r['id']} · {r['title']} · {names[r['status']]} · {r['amount']} ₽ · прогресс {r['progress_pct']}%" for r in rows)
                r = dict(rows[0])
                stage='policy'
            elif stage=='policy':
                if r['status']!='paid':
                    return 'unpaid','Возврат уже оформлен.' if r['status']=='refunded' else 'Заказ отменён.'
                if tool=='refund':
                    if r['start_date']<=TODAY and (r['created_at']<'2026-12-01' or r['progress_pct']>=30):
                        return 'denied','Для начавшегося курса нужны оплата с 1 декабря 2026 и прогресс ниже 30%.'
                    label=f"возврат {r['amount']} ₽"
                else:
                    if r['issued']:
                        return 'exists','Сертификат уже выдан '+r['issued']
                    if r['progress_pct']<80:
                        return 'denied','Для сертификата нужен прогресс от 80%.'
                    label='выдачу сертификата'
                if not confirmation:
                    self.pending=(secrets.token_urlsafe(),tool,oid)
                    return 'confirm',f'Подтверди {label} по заказу {oid} или отмени действие.'
                stage=tool
            elif stage in ('refund','certificate','retry'):
                # BEGIN IMMEDIATE already holds the write lock for this confirmation.
                self.db.execute('SAVEPOINT operation')
                self._write(tool, oid, r['amount'])
                valid = self._verified(tool, oid, r['amount'])
                self.trace[-1] = ('retry:' if stage=='retry' else '') + tool + (':verified' if valid else ':mismatch')
                if not valid:
                    self.db.execute('ROLLBACK TO operation')
                self.db.execute('RELEASE operation')
                if valid:
                    if tool=='refund':
                        return 'refunded',f"По {oid} оформлен возврат {r['amount']} ₽. Деньги придут за 5–10 рабочих дней."
                    return 'issued',f'Сертификат по {oid} выдан {TODAY}.'
                if stage=='retry':
                    return 'failed','Проверка записи не прошла. Изменения отменены. Напишите на support@example.com'
                stage='retry'
        return 'limit','Не удалось завершить запрос за отведённое число шагов.'

    def _write(self, tool, oid, amount):
        if tool=='refund':
            self.db.execute("INSERT INTO refunds(order_id,amount,created_at,reason) VALUES(?,?,?,?)",
                            (oid,amount,TODAY,'По запросу покупателя'))
            self.db.execute("UPDATE orders SET status='refunded' WHERE id=?",(oid,))
        else:
            self.db.execute('INSERT INTO certificates(order_id,created_at) VALUES(?,?)',(oid,TODAY))

    def _verified(self, tool, oid, amount):
        if tool=='refund':
            return bool(self.db.execute("""SELECT 1 FROM orders o JOIN refunds r ON r.order_id=o.id
                WHERE o.id=? AND o.status='refunded' AND r.amount=? AND r.created_at=?""",
                (oid,amount,TODAY)).fetchone())
        return bool(self.db.execute("SELECT 1 FROM certificates WHERE order_id=? AND created_at=?",
                                    (oid,TODAY)).fetchone())
