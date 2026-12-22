import os,json,secrets,sqlite3
from threading import Lock
from fastapi import FastAPI,Response,HTTPException,Cookie
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from agent import Agent,ROOT,connect

app=FastAPI()
sessions={}
lock=Lock()
class Message(BaseModel):
    text:str=Field('',max_length=2000)
    confirmation:str=''
    cancel:bool=False

@app.get('/')
def index():
    return FileResponse(ROOT/'index.html')

@app.post('/chat')
def chat(m:Message,response:Response,sid:str=Cookie('')):
    with lock:
        if sid not in sessions:
            sid=secrets.token_urlsafe()
            response.set_cookie('sid',sid,httponly=True,samesite='strict')
            sessions[sid]=(None,None)
        db=connect(os.getenv('SHOP_DB',str(ROOT/'shop.db')))
        try:
            a=Agent(db,os.getenv('MODEL'))
            a.email,a.pending=sessions[sid]
            if m.cancel:
                sessions[sid]=(a.email,None)
                return dict(answer='Действие отменено.',steps=['cancel'],tokens=0,ms=0)
            r=a.run(m.text,m.confirmation)
            sessions[sid]=(a.email,a.pending)
            with open(ROOT/'chat.jsonl','a') as f:
                print(json.dumps({k:r[k] for k in ('steps','tokens','ms','code')}),file=f)
            return dict(**r,mode=a.model or 'Автономно')
        except (OSError,ValueError,KeyError) as e:
            raise HTTPException(503,'Проверь Ollama, модель и доступ к файлам.') from e
        finally:
            db.close()
