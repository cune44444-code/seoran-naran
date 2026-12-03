import os,json,base64,urllib.request,urllib.parse, re
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
N='https://open.api.nexon.com/maplestory/v1/'
M='https://maplestory.io/api/KMS/latest/'
def fetch(url,headers=None):
 with urllib.request.urlopen(urllib.request.Request(url,headers=headers or {'User-Agent':'SeoranNaran/1.0'}),timeout=25) as r:
  return r.read(15000000)
def api(path,**params):
 key=os.environ.get('NEXON_API_KEY')
 if not key: raise ValueError('NEXON_API_KEY 설정 필요')
 return json.loads(fetch(N+path+'?'+urllib.parse.urlencode(params),{'x-nxopen-api-key':key}))
def image(url):
 data=fetch(url)
 if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('렌더러가 PNG 이미지를 반환하지 않았습니다.')
 return 'data:image/png;base64,'+base64.b64encode(data).decode()
@lru_cache(maxsize=128)
def items(q):
 raw=json.loads(fetch(M+'item?'+urllib.parse.urlencode({'searchFor':q,'count':100})))
 if isinstance(raw,dict): raw=raw.get('items',raw.get('data',raw.get('results',[])))
 if not isinstance(raw,list): raise ValueError('아이템 검색 응답 형식 확인 필요')
 return [{'id':int(x.get('id',x.get('itemId'))),'name':x.get('name','')} for x in raw if isinstance(x,dict) and str(x.get('id',x.get('itemId',''))).isdigit() and q.casefold() in str(x.get('name','')).casefold()][:40]
def slot(i):
 if 20000<=i<30000 or 50000<=i<60000:return '성형'
 if 30000<=i<50000 or 60000<=i<80000:return '헤어'
 return {100:'모자',101:'얼굴장식',102:'눈장식',103:'귀고리',104:'상의',105:'한벌옷',106:'하의',107:'신발',108:'장갑',109:'방패',110:'망토'}.get(i//10000,'무기' if 120<=i//10000<=179 else '')
def part(s):
 for k in ['얼굴장식','눈장식','귀고리','한벌옷','모자','상의','하의','신발','장갑','망토','방패','무기']:
  if k in s:return k
 return ''
def outfit(name):
 ocid=api('id',character_name=name)['ocid']
 endpoints=['character/basic','character/beauty-equipment','character/item-equipment','character/cashitem-equipment']
 with ThreadPoolExecutor(4) as ex: basic,beauty,equip,cash=list(ex.map(lambda e:api(e,ocid=ocid),endpoints))
 slots={}; warnings=[]
 for row in equip.get('item_equipment') or []:
  p=part(row.get('item_equipment_slot','')); n=row.get('item_shape_name') or row.get('item_name')
  if p and n:slots[p]={'name':n,'id':None}
 preset=cash.get('preset_no')
 rows=cash.get('cash_item_equipment_base') or []
 # Active preset takes precedence over base entries where slots overlap.
 rows=rows+(cash.get('cash_item_equipment_preset_'+str(preset)) or [])
 for row in rows:
  p=part(row.get('cash_item_equipment_slot',''));n=row.get('cash_item_name')
  if p and n:slots[p]={'name':n,'id':None}
 face=(beauty.get('character_face') or {}).get('face_name')
 hair=(beauty.get('character_hair') or {}).get('hair_name')
 if face:slots['성형']={'name':face,'id':None}
 if hair:slots['헤어']={'name':hair,'id':None}
 def resolve(kv):
  p,x=kv
  try:
   found=[i for i in items(x['name']) if i['name']==x['name'] and slot(i['id'])==p]
   if len(found)==1:x['id']=found[0]['id']
   elif len(found)>1:return p+' 색상/성별 ID 선택 필요'
   else:return p+' 리소스 없음: '+x['name']
  except Exception as e:return p+' 검색 오류: '+str(e)
 with ThreadPoolExecutor(3) as ex:warnings=[x for x in ex.map(resolve,slots.items()) if x]
 skin=beauty.get('character_skin') or {}; sn=skin.get('skin_name') if isinstance(skin,dict) else str(skin)
 return {'name':name,'slots':slots,'skin':sn,'gender':basic.get('character_gender'),'warnings':warnings,'original':basic.get('character_image')}
def render(ids,skin):
 if not ids: raise ValueError('최소 성형 또는 장비 ID가 필요합니다.')
 return image(M+'Character/feetCenter/'+str(skin)+'/'+','.join(map(str,ids))+'/stand1/0?resize=1')
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self):
  p=urllib.parse.urlsplit(self.path);q=urllib.parse.parse_qs(p.query)
  if not p.path.startswith('/api/'):return super().do_GET()
  try:
   get=lambda k,d='':q.get(k,[d])[0]
   if p.path=='/api/character':
    o=api('id',character_name=get('name'))['ocid'];u=api('character/basic',ocid=o)['character_image'];
    if urllib.parse.urlsplit(u).hostname!='open.api.nexon.com':raise ValueError('지원하지 않는 이미지 주소')
    out={'image':image(u)}
   elif p.path=='/api/outfit':out=outfit(get('name'))
   elif p.path=='/api/items':out={'items':items(get('q')[:80])} if get('q').strip() else {'items':[]}
   elif p.path=='/api/render':
    ids=[int(i) for i in get('ids').split(',') if i];skin=int(get('skin','2000'))
    if len(ids)>30 or any(i<1 or i>9999999 for i in ids) or not 2000<=skin<=2999:raise ValueError('잘못된 장비 ID')
    out={'image':render(ids,skin)}
   else:raise ValueError('지원하지 않는 API')
   status=200
  except Exception as e:out={'error':str(e)};status=400
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(json.dumps(out,ensure_ascii=False).encode())
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
