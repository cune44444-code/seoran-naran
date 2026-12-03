import os, urllib.request, urllib.parse, json, base64
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self):
  if self.path.startswith('/api/character?'):
   try:
    key=os.environ.get('NEXON_API_KEY'); assert key, '서버 API 키를 설정해 주세요.'
    name=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)['name'][0]
    def api(path,params):
     req=urllib.request.Request('https://open.api.nexon.com/maplestory/v1/'+path+'?'+urllib.parse.urlencode(params),headers={'x-nxopen-api-key':key});return json.load(urllib.request.urlopen(req,timeout=15))
    ocid=api('id',{'character_name':name})['ocid'];url=api('character/basic',{'ocid':ocid})['character_image'];assert urllib.parse.urlsplit(url).hostname=='open.api.nexon.com','지원하지 않는 이미지 주소';data=urllib.request.urlopen(url,timeout=15).read();out={'image':'data:image/png;base64,'+base64.b64encode(data).decode()};status=200
   except Exception as e:out={'error':str(e)};status=400
   self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.end_headers();self.wfile.write(json.dumps(out,ensure_ascii=False).encode());return
  super().do_GET()
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
