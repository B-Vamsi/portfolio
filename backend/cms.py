import json, re, uuid
from pathlib import Path
from flask import request,jsonify,Response
from sqlalchemy.exc import SQLAlchemyError

def register(app,db,auth):
 class Content(db.Model):
  __tablename__='portfolio_content'
  id=db.Column(db.Integer,primary_key=True)
  data=db.Column(db.JSON,nullable=False)
 class Asset(db.Model):
  __tablename__='portfolio_asset'
  id=db.Column(db.String(32),primary_key=True)
  mime=db.Column(db.String(40),nullable=False)
  data=db.Column(db.LargeBinary,nullable=False)
 seed=json.loads(Path(__file__).with_name('portfolio_seed.json').read_text())
 def current():
  row=db.session.get(Content,1)
  return row.data if row else seed
 @app.get('/api/portfolio')
 def portfolio():return jsonify(current())
 @app.put('/api/admin/portfolio')
 @auth
 def publish():
  d=request.get_json(silent=True)
  def valid(v,example):
   if isinstance(example,str):return isinstance(v,str) and len(v)<=12000
   if isinstance(example,list):return isinstance(v,list) and len(v)<=200 and all(isinstance(x,str) and len(x)<=12000 for x in v)
   return False
  try:
   if not isinstance(d,dict) or set(d)!=set(seed):raise ValueError()
   if set(d['profile'])!=set(seed['profile']) or not all(valid(d['profile'][k],v) for k,v in seed['profile'].items()):raise ValueError()
   schemas={'projects':{'title':'','kind':'','stack':'','desc':'','theme':'','symbol':'','image':'','url':'','linkLabel':'','overview':'','contributions':[],'features':[],'note':'','github':''},'experience':seed['experience'][0],'skills':seed['skills'][0],'faq':{'question':'','answer':''}}
   for section,schema in schemas.items():
    if not isinstance(d[section],list) or len(d[section])>200:raise ValueError()
    for item in d[section]:
     if not isinstance(item,dict) or not set(item)<=set(schema) or not all(valid(v,schema[k]) for k,v in item.items()):raise ValueError()
     for k,v in schema.items():item.setdefault(k,[] if isinstance(v,list) else '')
   for item in [d['profile']]+d['projects']:
    for k in ('url','github','linkedin'):
     if item.get(k) and not re.match(r'^https?://[^\s]+$',item[k]):raise ValueError()
    for k in ('image','hero','aboutImage','avatar','resume'):
     if k in item and item[k] and not re.fullmatch(r'(?:images/[\w./-]+|resume\.pdf|/api/assets/[a-f0-9]{32})',item[k]):raise ValueError()
   if not d['profile']['name'].strip():raise ValueError()
  except (ValueError,TypeError,KeyError,AttributeError):return jsonify(error='Invalid content or URL. Use HTTP(S) links and uploaded assets.'),400
  try:
   row=db.session.get(Content,1)
   if row:row.data=d
   else:db.session.add(Content(id=1,data=d))
   db.session.commit();return jsonify(d)
  except SQLAlchemyError:db.session.rollback();return jsonify(error='Unable to save content'),503
 @app.post('/api/admin/assets')
 @auth
 def upload():
  f=request.files.get('file')
  if not f:return jsonify(error='Choose a file'),400
  raw=f.read(8*1024*1024+1)
  if len(raw)>8*1024*1024:return jsonify(error='Maximum 8 MB'),413
  mime=next((m for prefix,m in [(b'%PDF-','application/pdf'),(b'\x89PNG\r\n\x1a\n','image/png'),(b'\xff\xd8\xff','image/jpeg')] if raw.startswith(prefix)),None)
  if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP':mime='image/webp'
  if not mime:return jsonify(error='Only PDF, PNG, JPEG or WebP supported'),400
  key=uuid.uuid4().hex;db.session.add(Asset(id=key,mime=mime,data=raw));db.session.commit();return jsonify(url='/api/assets/'+key)
 @app.get('/api/assets/<key>')
 def asset(key):
  row=db.session.get(Asset,key)
  if not row:return jsonify(error='Not found'),404
  return Response(row.data,mimetype=row.mime,headers={'X-Content-Type-Options':'nosniff','Content-Disposition':'attachment' if row.mime=='application/pdf' else 'inline','Cache-Control':'public, max-age=86400'})
