"""Local request extraction with conservative evidence checks."""
import re, json, os, urllib.request
from datetime import date

COUNTRIES={'турци':'Турция','турцию':'Турция','турция':'Турция','егип':'Египет','вьетнам':'Вьетнам','таиланд':'Таиланд','тайланд':'Таиланд','оаэ':'ОАЭ','дубай':'ОАЭ, Дубай','мальдив':'Мальдивы','грузи':'Грузия','антал':'Турция, Анталья','нячанг':'Вьетнам, Нячанг','пхукет':'Таиланд, Пхукет','бали':'Индонезия, Бали','китай':'Китай','хайнань':'Китай, Хайнань'}

def extract(text):
    t=text.lower(); out={}
    for key,value in sorted(COUNTRIES.items(),key=lambda x:len(x[1]),reverse=True):
        if re.search(r'\b'+key,t): out['destination']=value; break
    if re.search(r'\bсрочн\w*',t):out['priority']='Срочный'
    for key,pat in [('adults_count',r'\b(\d+)\s*взросл'),('children_count',r'\b(\d+)\s*(?:дет(?:ей|и|ям)|реб[её]н|ребят)'),('tourists_count',r'\b(\d+)\s*(?:человек|турист|персон)'),('rooms_count',r'\b(\d+)\s*номер')]:
        m=re.search(pat,t)
        if m and (0 if key=='children_count' else 1)<=int(m[1])<= (100 if key=='children_count' else 1000):out[key]=int(m[1])
    if re.search(r'без детей',t):out['children_count']=0
    m=re.search(r'\b(?:из|вылет из)\s+(астан[ыа]|алматы|алма-аты|шымкент[а]?|караганды|актау|актобе)',t)
    if m:out['departure_city']={'астаны':'Астана','астана':'Астана','алма-аты':'Алматы','шымкента':'Шымкент','караганды':'Караганда'}.get(m[1],m[1].capitalize())
    m=re.search(r'(?:бюджет\s*(?:до|около|:)?\s*|до\s+)(\d[\d ]*(?:[.,]\d+)?)\s*(млн|миллион\w*|тыс\w*|к\b|₸|тенге|тг)?',t)
    if m and (m[2] or 'бюджет' in m[0]):
        n=float(m[1].replace(' ','').replace(',','.')); unit=m[2] or ''; n*=1000000 if unit.startswith(('млн','миллион')) else 1000 if unit.startswith(('тыс','к')) else 1
        if 0<n<=9999999999:out['budget']=n
    m=re.search(r'\b([345])\s*(?:\*|зв[её]зд)',t)
    if m:out['hotel_category']=m[1]+'*'
    for pattern,value in [(r'ультра\s+вс[её]\s+включено|\buai\b','UAI'),(r'вс[её]\s+включено|\bai\b','AI'),(r'без питания|\bro\b','RO'),(r'полупансион|\bhb\b','HB'),(r'полный пансион|\bfb\b','FB'),(r'завтрак|\bbb\b','BB')]:
        if re.search(pattern,t):out['meal_plan']=value;break
    ages=[int(x) for x in re.findall(r'(?:реб[её]н(?:ок|ку|ка)\s*|возраст\s*[: ]*)(\d{1,2})\s*(?:лет|год(?:а)?)(?!\w)',t)]
    if ages and len(ages)==out.get('children_count') and all(0<=x<=17 for x in ages):out['child_ages']=ages
    dates=re.findall(r'\b\d{4}-\d{2}-\d{2}\b',t)
    try:
        if len(dates)==2 and date.fromisoformat(dates[0])<=date.fromisoformat(dates[1]):out.update(start_date=dates[0],end_date=dates[1])
    except ValueError:pass
    return out

def generate(prompt, structured=False):
    payload={'model':os.environ.get('TOUR_OLLAMA_MODEL','qwen2.5:3b'),'prompt':prompt,'stream':False,'options':{'temperature':0.1,'num_predict':450,'repeat_penalty':1.2}}
    if structured:payload['format']='json'
    req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=40) as res:return json.load(res)['response'].strip()

def smart_extract(text):
    fields=extract(text); engine='Локальный разбор'
    try:
        raw=generate('Извлеки только явно указанные поля из сообщения. Не угадывай. JSON: {"client_name":"точная цитата имени", "hotel_name":"точная цитата названия отеля", "destination":"точная цитата направления"}. Неизвестные поля пропусти. Сообщение: '+json.dumps(text,ensure_ascii=False),True)
        data=json.loads(raw)
        if isinstance(data,dict):
            for key in ('client_name','hotel_name','destination'):
                v=data.get(key)
                if key not in fields and isinstance(v,str) and 2<=len(v)<=150 and v.casefold() in text.casefold():
                    # Require explicit labels for personal name and hotel; destination must follow travel preposition.
                    pattern={'client_name':r'(?:меня зовут|имя\s*:|клиент\s*:)\s*','hotel_name':r'(?:отель|гостиница)\s*[:«" ]*','destination':r'(?:\bв|\bна)\s+'}[key]
                    if re.search(pattern+re.escape(v),text,re.I):fields[key]=v
            engine='Qwen + проверка по исходному тексту'
    except Exception:pass
    return {'fields':fields,'engine':engine}
