"""Additional CRM tables and authenticated routes. No external booking or payment calls."""
import base64, binascii, json, os, urllib.request, urllib.error
from datetime import date, timedelta
from pathlib import Path
from fastapi import HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from typing import Literal

SCHEMA='''
CREATE TABLE IF NOT EXISTS operators(id INTEGER PRIMARY KEY, name TEXT NOT NULL, contact TEXT NOT NULL DEFAULT '', terms TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS hotels(id INTEGER PRIMARY KEY, name TEXT NOT NULL, destination TEXT NOT NULL, stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5), meal TEXT NOT NULL, description TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS tours(id INTEGER PRIMARY KEY, hotel_id INTEGER NOT NULL REFERENCES hotels(id), operator_id INTEGER NOT NULL REFERENCES operators(id), title TEXT NOT NULL, departure TEXT NOT NULL, nights INTEGER NOT NULL CHECK(nights>0), price INTEGER NOT NULL CHECK(price>=0), currency TEXT NOT NULL DEFAULT 'KZT', notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS offers(id INTEGER PRIMARY KEY, request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE, tour_id INTEGER NOT NULL REFERENCES tours(id), price INTEGER NOT NULL CHECK(price>=0), status TEXT NOT NULL DEFAULT 'Предложен', notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS finances(id INTEGER PRIMARY KEY, request_id INTEGER NOT NULL UNIQUE REFERENCES requests(id) ON DELETE CASCADE, sale INTEGER NOT NULL CHECK(sale>=0), cost INTEGER NOT NULL CHECK(cost>=0), due TEXT, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY, finance_id INTEGER NOT NULL REFERENCES finances(id) ON DELETE CASCADE, amount INTEGER NOT NULL CHECK(amount>0), paid_on TEXT NOT NULL, method TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, request_id INTEGER REFERENCES requests(id) ON DELETE SET NULL, manager_id INTEGER REFERENCES managers(id), title TEXT NOT NULL, due TEXT NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE, title TEXT NOT NULL, category TEXT NOT NULL, filename TEXT NOT NULL, content BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS client_profiles(client_id INTEGER PRIMARY KEY REFERENCES clients(id) ON DELETE CASCADE, birthday TEXT, preferences TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS crm_seed(key TEXT PRIMARY KEY);
'''
class Operator(BaseModel):
    name:str=Field(min_length=2,max_length=150); contact:str=Field(default='',max_length=200); terms:str=Field(default='',max_length=1000)
class Hotel(BaseModel):
    name:str=Field(min_length=2,max_length=150); destination:str=Field(min_length=2,max_length=150); stars:int=Field(ge=1,le=5); meal:Literal['RO','BB','HB','FB','AI','UAI']; description:str=Field(default='',max_length=1000)
class Tour(BaseModel):
    hotel_id:int; operator_id:int; title:str=Field(min_length=2,max_length=150); departure:str=Field(min_length=2,max_length=100); nights:int=Field(ge=1,le=365); price:int=Field(ge=0,le=1000000000); currency:Literal['KZT','USD','EUR']='KZT'; notes:str=Field(default='',max_length=1000)
class Offer(BaseModel):
    request_id:int; tour_id:int; price:int=Field(ge=0,le=1000000000); status:Literal['Предложен','Выбран','Отклонён']='Предложен'; notes:str=Field(default='',max_length=1000)
class Finance(BaseModel):
    request_id:int; sale:int=Field(ge=0,le=1000000000); cost:int=Field(ge=0,le=1000000000); due:date|None=None; notes:str=Field(default='',max_length=1000)
class Payment(BaseModel):
    finance_id:int; amount:int=Field(gt=0,le=1000000000); paid_on:date; method:Literal['Наличные','Перевод','Карта','Банковский перевод']; notes:str=Field(default='',max_length=1000)
class Task(BaseModel):
    request_id:int|None=None; manager_id:int|None=None; title:str=Field(min_length=2,max_length=200); due:date; status:Literal['Открыта','Выполнена']='Открыта'; notes:str=Field(default='',max_length=1000)
class Profile(BaseModel):
    birthday:date|None=None; preferences:str=Field(default='',max_length=2000); notes:str=Field(default='',max_length=2000)
class Document(BaseModel):
    request_id:int; title:str=Field(min_length=2,max_length=150); category:Literal['Договор','Ваучер','Билет','Страховка','Другое']; filename:str=Field(min_length=1,max_length=200); content_b64:str=Field(max_length=7000000)
class AIInput(BaseModel):
    mode:Literal['Отчёт','Сообщение клиенту','Проверка заявки','Подбор из каталога']; request_id:int|None=None; instruction:str=Field(default='',max_length=1500)
class ExtractInput(BaseModel):
    text:str=Field(min_length=2,max_length=3000)
MODELS={'operators':Operator,'hotels':Hotel,'tours':Tour,'offers':Offer,'finances':Finance,'payments':Payment,'tasks':Task}
QUERIES={
 'operators':'SELECT * FROM operators ORDER BY name', 'hotels':'SELECT * FROM hotels ORDER BY destination,name',
 'tours':'SELECT t.*,h.name hotel,h.destination,h.stars,h.meal,o.name operator FROM tours t JOIN hotels h ON h.id=t.hotel_id JOIN operators o ON o.id=t.operator_id ORDER BY t.id DESC',
 'offers':'SELECT o.*,t.title tour,t.currency,h.name hotel,h.destination,h.meal,h.stars,c.name client FROM offers o JOIN tours t ON t.id=o.tour_id JOIN hotels h ON h.id=t.hotel_id JOIN requests r ON r.id=o.request_id JOIN clients c ON c.id=r.client_id ORDER BY o.id DESC',
 'finances':'SELECT f.*,c.name client,r.destination,COALESCE((SELECT SUM(amount) FROM payments WHERE finance_id=f.id),0) paid FROM finances f JOIN requests r ON r.id=f.request_id JOIN clients c ON c.id=r.client_id ORDER BY f.id DESC',
 'payments':'SELECT p.*,f.request_id,c.name client FROM payments p JOIN finances f ON f.id=p.finance_id JOIN requests r ON r.id=f.request_id JOIN clients c ON c.id=r.client_id ORDER BY p.paid_on DESC,p.id DESC',
 'tasks':'SELECT t.*,m.name manager FROM tasks t LEFT JOIN managers m ON m.id=t.manager_id ORDER BY t.status,t.due',
 'documents':'SELECT d.id,d.request_id,d.title,d.category,d.filename,length(d.content) size,c.name client FROM documents d JOIN requests r ON r.id=d.request_id JOIN clients c ON c.id=r.client_id ORDER BY d.id DESC'}

def register(app,db,user,protect,full_requests,now):
    import sqlite3
    with db() as c:c.executescript(SCHEMA)
    @app.get('/api/crm/data')
    def data(request:Request):
        user(request)
        with db() as c:
            result={k:[dict(x) for x in c.execute(q)] for k,q in QUERIES.items()}
            result['profiles']=[dict(x) for x in c.execute('SELECT * FROM client_profiles')]
            result['kpi']=[dict(x) for x in c.execute('''SELECT m.name,COUNT(r.id) total,SUM(CASE WHEN s.name IN ('Подтверждена','Завершена') THEN 1 ELSE 0 END) confirmed,COALESCE(SUM(CASE WHEN s.name IN ('Подтверждена','Завершена') THEN f.sale-f.cost ELSE 0 END),0) profit FROM managers m LEFT JOIN requests r ON r.manager_id=m.id LEFT JOIN statuses s ON s.id=r.status_id LEFT JOIN finances f ON f.request_id=r.id GROUP BY m.id''')]
        return result
    @app.post('/api/crm/{kind}')
    @app.put('/api/crm/{kind}/{item_id}')
    def save(kind:str,request:Request,body:dict,item_id:int|None=None):
        u=protect(request)
        if kind not in MODELS:raise HTTPException(404,'Раздел не найден')
        if kind in ('operators','hotels','tours') and u['role']!='admin':raise HTTPException(403,'Доступно администратору')
        try:values=MODELS[kind].model_validate(body).model_dump(mode='json')
        except Exception as e:raise HTTPException(422,'Проверьте поля: '+str(e)[:500])
        try:
            with db() as c:
                if kind=='payments':
                    f=c.execute('SELECT sale FROM finances WHERE id=?',(values['finance_id'],)).fetchone()
                    if not f:raise HTTPException(422,'Сделка не найдена')
                    paid=c.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE finance_id=? AND id!=?',(values['finance_id'],item_id or 0)).fetchone()[0]
                    if paid+values['amount']>f['sale']:raise HTTPException(422,'Оплата превышает сумму сделки')
                if kind=='finances' and item_id:
                    paid=c.execute('SELECT COALESCE(SUM(amount),0) FROM payments WHERE finance_id=?',(item_id,)).fetchone()[0]
                    if paid>values['sale']:raise HTTPException(422,'Сумма сделки меньше уже внесённых платежей')
                if item_id:
                    if not c.execute('UPDATE '+kind+' SET '+','.join(k+'=?' for k in values)+' WHERE id=?',(*values.values(),item_id)).rowcount:raise HTTPException(404,'Запись не найдена')
                else:item_id=c.execute('INSERT INTO '+kind+'('+','.join(values)+') VALUES('+','.join('?' for _ in values)+')',tuple(values.values())).lastrowid
                if kind=='offers' and values['status']=='Выбран':c.execute("UPDATE offers SET status='Отклонён' WHERE request_id=? AND id!=? AND status='Выбран'",(values['request_id'],item_id))
        except sqlite3.IntegrityError:raise HTTPException(409,'Проверьте связанные записи или дублирование')
        return {'id':item_id}
    @app.delete('/api/crm/{kind}/{item_id}')
    def delete(kind:str,item_id:int,request:Request):
        if protect(request)['role']!='admin':raise HTTPException(403,'Доступно администратору')
        if kind not in QUERIES:raise HTTPException(404,'Раздел не найден')
        try:
            with db() as c:
                if not c.execute('DELETE FROM '+kind+' WHERE id=?',(item_id,)).rowcount:raise HTTPException(404,'Запись не найдена')
        except sqlite3.IntegrityError:raise HTTPException(409,'Запись используется в других разделах')
        return {'ok':True}
    @app.put('/api/client-profile/{client_id}')
    def profile(client_id:int,body:Profile,request:Request):
        protect(request)
        with db() as c:
            if not c.execute('SELECT id FROM clients WHERE id=?',(client_id,)).fetchone():raise HTTPException(404,'Клиент не найден')
            c.execute('INSERT INTO client_profiles VALUES(?,?,?,?) ON CONFLICT(client_id) DO UPDATE SET birthday=excluded.birthday,preferences=excluded.preferences,notes=excluded.notes',(client_id, str(body.birthday) if body.birthday else None,body.preferences,body.notes))
        return {'ok':True}
    @app.post('/api/documents')
    def upload(body:Document,request:Request):
        protect(request)
        try:content=base64.b64decode(body.content_b64,validate=True)
        except (ValueError,binascii.Error):raise HTTPException(422,'Некорректный файл')
        suffix=Path(body.filename).suffix.lower()
        if not content or len(content)>5*1024*1024 or suffix not in ('.pdf','.png','.jpg','.jpeg','.docx','.txt'):raise HTTPException(422,'Допустимы PDF, JPG, PNG, DOCX, TXT до 5 МБ')
        with db() as c:
            if not c.execute('SELECT id FROM requests WHERE id=?',(body.request_id,)).fetchone():raise HTTPException(404,'Заявка не найдена')
            i=c.execute('INSERT INTO documents(request_id,title,category,filename,content) VALUES(?,?,?,?,?)',(body.request_id,body.title,body.category,Path(body.filename).name,content)).lastrowid
        return {'id':i}
    @app.get('/api/documents/{item_id}')
    def download(item_id:int,request:Request):
        user(request)
        from urllib.parse import quote
        with db() as c:r=c.execute('SELECT filename,content FROM documents WHERE id=?',(item_id,)).fetchone()
        if not r:raise HTTPException(404,'Файл не найден')
        return Response(r['content'],media_type='application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(r['filename'])})
    @app.post('/api/assistant/extract')
    def extract_request(body:ExtractInput,request:Request):
        protect(request)
        from smart_ai import smart_extract
        return smart_extract(body.text)

    @app.post('/api/assistant')
    def assistant(body:AIInput,request:Request):
        protect(request)
        with db() as c:
            if body.request_id:
                r=c.execute('SELECT r.*,s.name AS status FROM requests r JOIN statuses s ON s.id=r.status_id WHERE r.id=?',(body.request_id,)).fetchone()
                if not r:raise HTTPException(404,'Заявка не найдена')
                facts={k:r[k] for k in ('destination','start_date','end_date','budget','tourists_count','adults_count','children_count','hotel_name','meal_plan','departure_city','status')}
                facts['child_ages']=json.loads(r['child_ages'] or '[]')
                tours=[dict(x) for x in c.execute(QUERIES['tours'])]
            else:
                facts={'statuses':{x[0]:x[1] for x in c.execute('SELECT s.name,COUNT(r.id) FROM statuses s LEFT JOIN requests r ON r.status_id=s.id GROUP BY s.id')}}
        mode=body.mode
        if mode=='Отчёт':
            if body.request_id:raise HTTPException(422,'Для общего отчёта выберите все заявки')
            counts=facts['statuses']; total=sum(counts.values()); active=counts.get('Новая',0)+counts.get('В обработке',0)
            text=f'Всего заявок: {total}. В работе: {active}.\n'+ '\n'.join(f'{k}: {v}' for k,v in counts.items())+'\n\nСледующие действия: проверить новые обращения и сроки повторных контактов.'
        else:
            if not body.request_id:raise HTTPException(422,'Выберите конкретную заявку')
            missing=[label for key,label in [('start_date','дата вылета'),('end_date','дата возвращения'),('budget','бюджет'),('departure_city','город вылета'),('adults_count','состав взрослых и детей'),('meal_plan','питание')] if facts[key] is None or facts[key]=='']
            if mode=='Проверка заявки':
                text='Что уже известно: '+facts['destination']+f", туристов: {facts['tourists_count']}.\n\n"+('Нужно уточнить:\n'+'\n'.join('• '+x for x in missing) if missing else 'Основные параметры заполнены.')
            elif mode=='Подбор из каталога':
                dest=facts['destination'].split(',')[0].strip().casefold(); city=facts['departure_city'].casefold(); budget=facts['budget']
                matches=[x for x in tours if dest in x['destination'].casefold() and (not city or city==x['departure'].casefold()) and (budget is None or (x['currency']=='KZT' and x['price']<=budget))]
                matches.sort(key=lambda x:x['price']); matches=matches[:5]
                text='Варианты внутреннего каталога (тарифы не подтверждают цену для всей группы, даты и наличие):\n\n'+('\n'.join(f"• {x['hotel']} — {x['nights']} ночей, {x['price']:,} {x['currency']}, вылет: {x['departure']}" for x in matches) if matches else 'Нет вариантов по указанным ограничениям. Уточните бюджет или город вылета.')
                return {'text':text,'engine':'Каталог CRM','matches':matches}
            else:
                text='Здравствуйте! Получили вашу заявку на путешествие: '+facts['destination']+f". Количество туристов: {facts['tourists_count']}."
                if facts['start_date'] and facts['end_date']:text+=f" Даты: {facts['start_date']} — {facts['end_date']}."
                if facts['budget'] is not None:text+=f" Бюджет: {facts['budget']:,.0f} ₸."
                if missing:text+='\n\nПодскажите, пожалуйста: '+', '.join(missing)+'.'
                text+='\n\nПодберём варианты и уточним актуальную стоимость и наличие.'
        engine='Проверенные данные CRM'
        # Qwen may polish the draft, but cannot replace the verified facts or output raw JSON.
        try:
            from smart_ai import generate
            answer=generate('Ты редактор турагентства. Напиши на русском короткую вводную фразу или полезный следующий шаг, не повторяй факты, не добавляй числа, цены, отели, наличие, обещания. Не JSON. Задача: '+mode+'\nЧерновик: '+text+'\nУточнение: '+body.instruction)
            if answer and len(answer)<600 and not answer.startswith(('{','[','```')) and not any(ch.isdigit() for ch in answer) and len(set(answer.split()))>4:
                return {'text':text,'suggestion':answer,'engine':'CRM + Qwen (отдельная рекомендация)'}
        except Exception:pass
        return {'text':text,'engine':engine}
