#!/usr/bin/env python3
"""Initialize a fresh, private Umami instance via localhost. Never prints credentials."""
import argparse, json, os, re, secrets, uuid
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

parser=argparse.ArgumentParser()
parser.add_argument('--url',default='http://127.0.0.1:3400')
parser.add_argument('--access-file',required=True)
args=parser.parse_args()
config=(Path(__file__).parents[2]/'config.js').read_text()
site_id=re.search(r"\bwebsiteId: '([^']+)'",config).group(1)
qa_id=re.search(r"\btestWebsiteId: '([^']+)'",config).group(1)
access_path=Path(args.access_file).expanduser()
access_path.parent.mkdir(parents=True,exist_ok=True)
if access_path.exists(): access=json.loads(access_path.read_text())
else:
 access={'url':args.url,'username':'owner','password':secrets.token_urlsafe(30)}
 fd=os.open(access_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w') as f:json.dump(access,f,ensure_ascii=False,indent=2)
token=None

def api(path,body=None):
 headers={'Content-Type':'application/json'}
 if token:headers['Authorization']='Bearer '+token
 data=json.dumps(body).encode() if body is not None else None
 try:
  with urlopen(Request(args.url+path,data=data,headers=headers),timeout=60) as r:return json.load(r)
 except HTTPError as e:
  if e.code==404:return None
  raise RuntimeError(f'Umami API {path} returned HTTP {e.code}') from None

try:login=api('/api/auth/login',{'username':access['username'],'password':access['password']})
except RuntimeError:
 login=api('/api/auth/login',{'username':'admin','password':'umami'})
 token=login['token']
 api('/api/me/password',{'currentPassword':'umami','newPassword':access['password']})
 login=api('/api/auth/login',{'username':'admin','password':access['password']})
 token=login['token']
 api('/api/users/'+login['user']['id'],{'username':access['username']})
 login=api('/api/auth/login',{'username':access['username'],'password':access['password']})
token=login['token']
assert not login['user'].get('passwordChangeRequired'), 'Default password still active'
known_sites={row['id'] for row in api('/api/websites')['data']}
for site,name in [(site_id,'拾片官网 · 正式运营'),(qa_id,'拾片官网 · 验收测试（不计正式数据）')]:
 if site not in known_sites: api('/api/websites',{'id':site,'name':name,'domain':'1.15.67.220'})

def saved(kind,name,parameters,description):
 rows=api(f'/api/websites/{site_id}/{kind}')['data']
 found=next((r for r in rows if r['name']==name),None)
 return found or api(f'/api/websites/{site_id}/{kind}',{'name':name,'description':description,'parameters':parameters})
goals=[]
for name,event in [('点击下载安装包（非下载完成）','download_click'),('打开微信二维码（非添加好友）','contact_open'),('打开反馈草稿（非提交成功）','feedback_draft_open')]:
 goals.append(saved('goals',name,{'type':'event','value':event},'按访客/会话查看转化；事件次数可以包含重复点击。'))
funnels=[]
for name,events in [('访问 → 查看下载区 → 点击安装包',['landing_view','download_section_view','download_click']),('访问 → 打开二维码 → 点击保存',['landing_view','contact_open','wechat_qr_download'])]:
 funnels.append(saved('funnels',name,{'window':30,'steps':[{'type':'event','value':e} for e in events]},'同一会话 30 分钟内按顺序发生的行为；不代表安装完成或添加微信好友。'))

def component(kind,title,props=None):
 return {'id':str(uuid.uuid4()),'size':1,'component':{'type':kind,'websiteId':site_id,'entityId':site_id,'entityType':'website','title':title,'props':props or {}}}
def row(height,*columns):return {'id':str(uuid.uuid4()),'size':height,'columns':list(columns)}
rows=[
 row(150,component('TextBlock','如何阅读这些数据',{'text':'先看访问与来源，再看下载/联系转化。下载点击不等于下载完成；打开二维码不等于已加好友。测试数据位于独立验收站点。活动链接使用 utm_source、utm_medium、utm_campaign、utm_content。'})),
 row(150,component('WebsiteMetricsBar','访问概览')),
 row(330,component('WebsiteChart','访问趋势')),
 row(250,*[component('Goal',g['name'],{'reportId':g['id']}) for g in goals]),
 row(380,*[component('Funnel',f['name'],{'reportId':f['id']}) for f in funnels]),
 row(350,component('MetricsTable','访问来源',{'type':'referrer','limit':10}),component('MetricsTable','操作系统',{'type':'os','limit':10})),
 row(350,component('UTM','推广渠道',{'param':'utm_source','limit':10}),component('UTM','推广活动',{'param':'utm_campaign','limit':10})),
 row(350,component('MetricsTable','行为事件',{'type':'event','limit':20}),component('MetricsTable','设备类型',{'type':'device','limit':10})),
]
boards=api('/api/boards')['data'];board=next((b for b in boards if b['name']=='拾片 · 增长与转化'),None)
if not board:board=api('/api/boards',{'type':'website','name':'拾片 · 增长与转化','description':'正式站点；包含访问、渠道、目标与转化漏斗。','parameters':{'websiteId':site_id,'rows':rows}})
access.update({'website_id':site_id,'qa_website_id':qa_id,'board_url':args.url+'/boards/'+board['id'],'board_id':board['id']})
access_path.write_text(json.dumps(access,ensure_ascii=False,indent=2));access_path.chmod(0o600)
print('Private analytics initialized: default password replaced; production/QA sites, 3 goals, 2 funnels, and growth board ready.')
