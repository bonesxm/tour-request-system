from fastapi.testclient import TestClient
import app as service


def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(service,'DB',tmp_path/'fresh.db')
    monkeypatch.delenv('TOUR_ADMIN_PASSWORD',raising=False)
    service.initialize()
    with service.db() as c:
        assert c.execute('SELECT COUNT(*) FROM managers').fetchone()[0]==0
        assert c.execute('SELECT COUNT(*) FROM requests').fetchone()[0]==0
        assert c.execute('SELECT COUNT(*) FROM clients').fetchone()[0]==0
        c.execute('INSERT INTO managers(name,email,password_hash,role) VALUES(?,?,?,?)',('QA','qa@example.test',service.pw_hash('Long-Password-123'),'admin'))
    return TestClient(service.app)


def auth(client,email='qa@example.test',password='Long-Password-123'):
    return client.post('/api/login',json={'email':email,'password':password})


def test_new_database_has_no_demo_and_persists(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        assert c.get('/api/health').json()=={'status':'ok'}
        assert c.get('/api/clients').status_code==401
        assert auth(c).status_code==200
        assert c.get('/api/requests').json()==[]
        assert c.get('/api/clients').json()==[]
        assert c.get('/api/dashboard').json()['total']==0
        row={'client_name':'QA Client','email':'client@example.test','destination':'Алматы','budget':1000,'tourists_count':1}
        rid=c.post('/api/requests',json=row).json()['id']
        assert c.get('/api/clients').json()[0]['request_count']==1
        assert c.put(f'/api/requests/{rid}',json={**row,'status':'Подтверждена'}).status_code==200
        service.initialize()
        assert c.get('/api/dashboard').json()['budget']==1000
        assert 'QA Client' in c.get('/api/export').text
        assert c.get('/api/requests').json()[0]['status']=='Подтверждена'
        assert c.delete(f'/api/requests/{rid}').status_code==200
        assert c.get('/api/dashboard').json()['total']==0


def test_permissions_and_password(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        assert auth(c).status_code==200
        data={'name':'QA Manager','email':'manager@example.test','password':'Manager-Password-123'}
        assert c.post('/api/managers',json=data).status_code==201
        assert c.post('/api/password',json={'current_password':'Long-Password-123','new_password':'Changed-Password-123'}).status_code==200
        assert c.get('/api/me').status_code==401
        assert auth(c,password='Long-Password-123').status_code==401
        assert auth(c,password='Changed-Password-123').status_code==200
        assert c.post('/api/logout').status_code==200
        assert auth(c,email=data['email'],password=data['password']).status_code==200
        assert c.post('/api/managers',json={**data,'email':'another@example.test'}).status_code==403
        assert c.delete('/api/requests/1').status_code==403
        assert c.post('/api/requests',json={'client_name':'QA','destination':'Алматы'},headers={'Origin':'https://untrusted.example'}).status_code==403


def test_login_rate_limit(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        for _ in range(8): assert auth(c,password='bad').status_code==401
        assert auth(c).status_code==429


def test_export_formula_protection(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        assert auth(c).status_code==200
        assert c.post('/api/requests',json={'client_name':'=1+1','destination':'Алматы'}).status_code==201
        assert "'=1+1" in c.get('/api/export').text


def test_travel_details_roundtrip(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        assert auth(c).status_code==200
        data={'client_name':'Family','destination':'Анталья','adults_count':2,'children_count':1,'child_ages':[7],
              'departure_city':'Астана','trip_type':'Пакетный тур','hotel_category':'5*','meal_plan':'AI — всё включено',
              'hotel_name':'Hotel','rooms_count':1,'transport':'Авиа','priority':'Срочный','follow_up_date':'2027-01-12',
              'source':'WhatsApp','internal_note':'Уточнить даты','budget':700000}
        r=c.post('/api/requests',json=data); assert r.status_code==201,r.text
        rid=r.json()['id']; row=c.get('/api/requests').json()[0]
        assert row['tourists_count']==3
        for k,v in data.items(): assert row[k]==v,(k,row[k],v)
        assert c.post('/api/requests',json={**data,'child_ages':[]}).status_code==422
        assert c.post('/api/requests',json={**data,'child_ages':[18]}).status_code==422
        assert c.put(f'/api/requests/{rid}',json={**data,'children_count':2,'child_ages':[3,7]}).status_code==200
        service.initialize(); row=c.get('/api/requests').json()[0]
        assert row['tourists_count']==4 and row['child_ages']==[3,7]
        assert c.patch(f'/api/requests/{rid}/status',json={'status':'Подтверждена'}).status_code==200
        assert 'Астана' in c.get('/api/export').text and 'Возраст детей' in c.get('/api/export').text


def test_migration_preserves_original_data(tmp_path,monkeypatch):
    with isolated(tmp_path,monkeypatch) as c:
        assert auth(c).status_code==200
        assert c.post('/api/requests',json={'client_name':'Legacy','destination':'Алматы','tourists_count':3}).status_code==201
        with service.db() as conn:
            for column in service.TRIP_COLUMNS:
                conn.execute('ALTER TABLE requests DROP COLUMN '+column)
        service.initialize()
        row=c.get('/api/requests').json()[0]
        assert row['client_name']=='Legacy' and row['tourists_count']==3
        assert row['adults_count'] is None and row['child_ages']==[]
        assert c.get('/api/me').status_code==200
        assert auth(c).status_code==200
