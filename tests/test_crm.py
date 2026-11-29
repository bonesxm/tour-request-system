import os, subprocess, sys
from pathlib import Path

def test_starter_and_crm(tmp_path):
    env=dict(os.environ,TOUR_DB_PATH=str(tmp_path/'crm.db'),TOUR_ADMIN_PASSWORD='testpassword123',TOUR_ADMIN_EMAIL='admin@tour.local')
    code='''
from app import app
from seed_crm import main
from fastapi.testclient import TestClient
import base64
main();main()
c=TestClient(app)
assert c.get('/api/crm/data').status_code==401
assert c.post('/api/login',json={'email':'admin@tour.local','password':'testpassword123'}).status_code==200
r=c.get('/api/crm/data').json()
assert len(r['hotels'])==10 and len(r['tours'])==20 and len(r['offers'])==24
assert len(c.get('/api/requests').json())==12
assert c.put('/api/client-profile/1',json={'preferences':'Sea'}).status_code==200
f=r['finances'][0]
assert c.post('/api/crm/payments',json={'finance_id':f['id'],'amount':f['sale']+1,'paid_on':'2026-11-28','method':'Карта'}).status_code==422
assert c.post('/api/crm/tasks',json={'title':'Call','due':'2026-12-01','status':'Открыта'}).status_code==200
p=c.post('/api/documents',json={'request_id':1,'title':'Checklist','category':'Другое','filename':'check.txt','content_b64':base64.b64encode(b'Checklist').decode()})
assert p.status_code==200,p.text
assert c.get('/api/documents/'+str(p.json()['id'])).content==b'Checklist'
assert c.get('/crm.js').status_code==200
'''
    subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1],env=env,check=True)
