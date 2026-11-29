import smart_ai

def test_extract_total_not_adults(monkeypatch):
    monkeypatch.setattr(smart_ai,'generate',lambda *a: '{"client_name":"Иван","destination":"Турция","hotel_name":"Hotel"}')
    result=smart_ai.smart_extract('срочно нужен тур на 4 человека в турцию')['fields']
    assert result=={'destination':'Турция','priority':'Срочный','tourists_count':4}

def test_extract_family():
    r=smart_ai.extract('В Турцию, 2 взрослых 1 ребенок, вылет из Астаны, бюджет до 1,2 млн тенге, 5 звезд, все включено')
    assert r['adults_count']==2 and r['children_count']==1 and r['budget']==1200000 and r['departure_city']=='Астана' and r['meal_plan']=='AI'
    assert 'child_ages' not in r

def test_no_invented_budget():
    assert 'budget' not in smart_ai.extract('Тур в Турцию до 5 декабря')

def test_model_failure(monkeypatch):
    def fail(*a): raise OSError('offline')
    monkeypatch.setattr(smart_ai,'generate',fail)
    assert smart_ai.smart_extract('4 человека')['fields']=={'tourists_count':4}

def test_authenticated_assistant_and_persistence(tmp_path):
    import os, subprocess, sys
    from pathlib import Path
    env=dict(os.environ,TOUR_DB_PATH=str(tmp_path/'smart.db'),TOUR_ADMIN_PASSWORD='testpassword123',TOUR_ADMIN_EMAIL='admin@tour.local')
    code='''
import smart_ai
from app import app
from fastapi.testclient import TestClient
from seed_crm import main
main()
smart_ai.generate=lambda *a,**k: '{"destination":"Турция"}'
c=TestClient(app)
assert c.post('/api/assistant/extract',json={'text':'4 человека'}).status_code==401
assert c.post('/api/login',json={'email':'admin@tour.local','password':'testpassword123'}).status_code==200
r=c.post('/api/assistant/extract',json={'text':'срочно нужен тур на 4 человека в Турцию'})
assert r.status_code==200,r.text
f=r.json()['fields']; assert f=={'destination':'Турция','priority':'Срочный','tourists_count':4},f
new=c.post('/api/requests',json={'client_name':'Проверка ИИ',**f,'adults_count':None,'children_count':None,'child_ages':[]})
assert new.status_code==201,new.text
rid=new.json()['id']; row=next(x for x in c.get('/api/requests').json() if x['id']==rid)
assert row['tourists_count']==4 and row['adults_count'] is None and row['children_count'] is None
for mode in ['Сообщение клиенту','Проверка заявки','Подбор из каталога','Отчёт']:
    result=c.post('/api/assistant',json={'mode':mode,'request_id':None if mode=='Отчёт' else rid})
    assert result.status_code==200,result.text
    assert not result.json()['text'].startswith('{'),result.text
assert 'Подскажите' in c.post('/api/assistant',json={'mode':'Сообщение клиенту','request_id':rid}).json()['text']
'''
    subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1],env=env,check=True)
