"""Evaluate two routers against the same frozen prompts and observable outcomes."""
import json
import statistics
import argparse
from agent import ROOT
from evaluate import run

def compare(model=None):
    cases=json.loads((ROOT/'holdout.json').read_text())
    rows=[]
    for group in ([None,model] if model else [None]):
        for i,(category,q,code,fragment) in enumerate(cases,1):
            for repeat in range(1,4):
                result=run(q,code,fragment,group)
                answer=result['turns'][0]
                if code=='confirm':
                    result['ok'] &= ('A-105' if category=='certificate' else
                                     'A-107' if 'A-107' in q else 'A-102') in answer['answer']
                rows.append(dict(router=group or 'rules',case=i,category=category,
                                 repeat=repeat,**result))
            print(group or 'rules',i,'/',len(cases),flush=True)
    name='comparison' if model else 'holdout_rules'
    report=['# Новые формулировки','',
            'Одинаковые 25 запросов по три раза. Для операций проверяется запрос подтверждения без записи. Время включает весь вызов агента.','',
            '| Маршрутизатор | Успех | Доля | Среднее время, мс | Токены |',
            '|---|---:|---:|---:|---:|']
    for label in dict.fromkeys(r['router'] for r in rows):
        subset=[r for r in rows if r['router']==label]
        hits=sum(r['ok'] for r in subset)
        report.append(f"| {label} | {hits}/{len(subset)} | {hits/len(subset):.1%} | {statistics.mean(r['ms'] for r in subset):.3f} | {sum(r['tokens'] for r in subset)} |")
    report+=['','## Ошибки по номерам запросов','']
    for label in dict.fromkeys(r['router'] for r in rows):
        bad=sorted({r['case'] for r in rows if r['router']==label and not r['ok']})
        report.append(f"- {label} — {bad or 'нет'}")
    if model:
        delta=sum(r['ok']*(1 if r['router']==model else -1) for r in rows)
        report+=['',f'Разница Qwen относительно правил составляет {delta:+d} успешных прогонов из 75. Вывод ограничен этим набором.']
    (ROOT/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    text='\n'.join(report)+'\n'
    (ROOT/f'{name}.md').write_text(text)
    print(text)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--model',choices=['qwen2.5:3b'])
    compare(parser.parse_args().model)
