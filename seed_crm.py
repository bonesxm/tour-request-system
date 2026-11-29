"""One-time starter dataset; all people, contacts, transactions and inventory are fictional. Never overwrites existing rows."""
from app import db, now, RequestData, write_request
from datetime import date,timedelta

def main():
    with db() as c:
        if c.execute("SELECT 1 FROM crm_seed WHERE key='starter-v3'").fetchone():return
        u=c.execute("SELECT id FROM managers WHERE active=1 ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END,id LIMIT 1").fetchone()
        if not u:raise SystemExit('Create administrator first')
        if c.execute('SELECT 1 FROM requests LIMIT 1').fetchone():
            print('Existing requests found; starter records not mixed with existing clients. Use a separate installation for populated workspace.')
            return
        ops=[]
        for name,terms in [('Meridian Travel','Пакетные туры'),('Atlas Holidays','Индивидуальные маршруты'),('Azure Voyages','Пляжные направления')]:
            ops.append(c.execute('INSERT INTO operators(name,terms) VALUES(?,?)',(name,terms)).lastrowid)
        places=[('Турция, Анталья','Luma Coast Resort','AI',5,860000),('ОАЭ, Дубай','Maris Bay Hotel','BB',5,620000),('Египет, Шарм-эш-Шейх','Coral Vale Resort','AI',5,740000),('Таиланд, Пхукет','Palm Haven Suites','BB',4,970000),('Мальдивы, Мале','Aster Lagoon Retreat','HB',5,1650000),('Грузия, Батуми','Caspian Garden Hotel','BB',4,350000),('Вьетнам, Нячанг','Lotus Shore Hotel','BB',4,780000),('Турция, Белек','Olive Dunes Resort','UAI',5,1250000),('ОАЭ, Рас-эль-Хайма','Dune Pearl Resort','HB',5,890000),('Индонезия, Бали','Sora Garden Villas','BB',4,1150000)]
        tours=[]
        for i,(dest,hotel,meal,stars,price) in enumerate(places):
            h=c.execute('INSERT INTO hotels(name,destination,stars,meal,description) VALUES(?,?,?,?,?)',(hotel,dest,stars,meal,'Семейный отдых; условия уточняются у поставщика.')).lastrowid
            for nights in (7,10):
                tours.append(c.execute('INSERT INTO tours(hotel_id,operator_id,title,departure,nights,price,notes) VALUES(?,?,?,?,?,?,?)',(h,ops[i%3],f'{dest} · {nights} ночей',['Астана','Алматы'][i%2],nights,price+(nights-7)*45000,'Расчётная стоимость пакета; наличие и тариф требуют подтверждения.')).lastrowid)
        names=['Алия Сарсенова','Данияр Касымов','Мадина Нурланова','Арман Бекетов','Сабина Омарова','Тимур Алимов','Жанель Рахимова','Ерлан Садыков','Амина Искакова','Аделя Муратова','Руслан Абдиев','Аружан Тлеубаева']
        today=date.today()
        for i,name in enumerate(names):
            dest,hotel,meal,stars,price=places[i%len(places)]; adults=2 if i%3!=1 else 1; children=1 if i%3==0 else 0
            status=['Новая','В обработке','Подтверждена','Завершена','Отменена'][i%5]; start=today+timedelta(days=(-18 if status=='Завершена' else 5+i*4))
            r=write_request(c,RequestData(client_name=name,email=f'client{i+1}@example.test',destination=dest,adults_count=adults,children_count=children,child_ages=[5+i%9] if children else [],start_date=start,end_date=start+timedelta(days=7),budget=price,status=status,departure_city=['Астана','Алматы'][i%2],hotel_name=hotel,hotel_category=f'{stars} звёзд',meal_plan=meal,trip_type='Пакетный',follow_up_date=today+timedelta(days=i%6-1),source=['WhatsApp','Instagram','Рекомендация'][i%3],priority='Высокий' if i%4==0 else 'Обычный',wishes='Удобный трансфер и комфортный номер'),dict(u))
            cid=c.execute('SELECT client_id FROM requests WHERE id=?',(r,)).fetchone()[0]
            c.execute('INSERT INTO client_profiles(client_id,preferences,notes) VALUES(?,?,?)',(cid,'Семейный отдых, питание включено' if children else 'Комфортный перелёт, удобное расположение','Предпочитает письменное согласование условий'))
            for j in (0,1):c.execute('INSERT INTO offers(request_id,tour_id,price,status) VALUES(?,?,?,?)',(r,tours[(i%10)*2+j],price+j*135000,'Выбран' if j==0 and status in ('Подтверждена','Завершена') else 'Предложен'))
            if status in ('Подтверждена','Завершена'):
                f=c.execute('INSERT INTO finances(request_id,sale,cost,due) VALUES(?,?,?,?)',(r,price,int(price*.88),str(start-timedelta(days=3)))).lastrowid
                c.execute('INSERT INTO payments(finance_id,amount,paid_on,method) VALUES(?,?,?,?)',(f,price if status=='Завершена' else price//3,str(today-timedelta(days=2)),'Перевод'))
            if status not in ('Отменена','Завершена'):c.execute('INSERT INTO tasks(request_id,manager_id,title,due,status) VALUES(?,?,?,?,?)',(r,u['id'],'Согласовать варианты поездки',str(today+timedelta(days=i%6-1)),'Открыта'))
        c.execute("INSERT INTO crm_seed VALUES('starter-v3')")
    print('TourFlow starter workspace created.')
if __name__=='__main__':main()
