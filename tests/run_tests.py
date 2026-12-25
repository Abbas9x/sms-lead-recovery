"""Runs the workflow in a real n8n server and sends it signed test texts.

n8n, its routing, code, Google Sheets, HTTP, email and wait steps are real.
Google Sheets, Twilio, Claude and the mail server are replaced by mock_services.js,
so nothing is sent, nothing is billed and no account is needed.

    cd tests && npm install && python3 run_tests.py
"""
import json,os,subprocess,sys,time,hmac,hashlib,base64,shutil,urllib.request as U,urllib.parse as Q
T_=os.path.dirname(os.path.abspath(__file__)); wf=sys.argv[1] if len(sys.argv)>1 else T_+'/../workflows/workflow-1-main.json'
R=T_; H=T_+'/.tmp'; shutil.rmtree(H,ignore_errors=True); os.makedirs(H)
# The Sheets node has Google's address built in, so point this local copy at the mock
tr=R+'/node_modules/n8n-nodes-base/dist/nodes/Google/Sheet/v2/transport/index.js'
c=open(tr).read(); open(tr,'w').write(c.replace('https://sheets.googleapis.com','http://127.0.0.1:9911'))
raw=open(wf).read().replace('https://api.twilio.com','http://127.0.0.1:9911').replace('https://api.anthropic.com','http://127.0.0.1:9911').replace('REPLACE_WITH_WEBHOOK_SECRET_PATH','in').replace('REPLACE_WITH_FOLLOWUP_SECRET_PATH','fu').replace('\\"delay_hours\\": 24','\\"delay_hours\\": 0.0006')
import uuid
w=json.loads(raw); w['versionId']=str(uuid.uuid4()); w['id']='wf1'; w['active']=False
for k in('activeVersionId','versionCounter','versionMetadata'): w.pop(k,None)
for x in w['nodes']:
    t=x['type'].split('.')[-1]; p=x['parameters']
    if t=='googleSheets': x['credentials']={'googleSheetsOAuth2Api':{'id':'c1','name':'s'}}
    if t=='emailSend': x['credentials']={'smtp':{'id':'c4','name':'m'}}
    if p.get('genericAuthType')=='httpBasicAuth': x['credentials']={'httpBasicAuth':{'id':'c2','name':'t'}}
    if p.get('genericAuthType')=='httpHeaderAuth': x['credentials']={'httpHeaderAuth':{'id':'c3','name':'c'}}
    if t=='webhook': x['webhookId']=p['path']
json.dump([w],open(H+'/w.json','w'))
json.dump([{'id':'c1','name':'s','type':'googleSheetsOAuth2Api','data':{'clientId':'a','clientSecret':'b','oauthTokenData':{'access_token':'x','token_type':'Bearer'}}},{'id':'c2','name':'t','type':'httpBasicAuth','data':{'user':'AC','password':'p'}},{'id':'c3','name':'c','type':'httpHeaderAuth','data':{'name':'x-api-key','value':'k'}},{'id':'c4','name':'m','type':'smtp','data':{'host':'127.0.0.1','port':9925,'secure':False,'disableStartTls':True,'user':'','password':''}}],open(H+'/c.json','w'))
E={**os.environ,'N8N_USER_FOLDER':H,'N8N_ENCRYPTION_KEY':'k'*32,'N8N_PORT':'5679','N8N_LISTEN_ADDRESS':'127.0.0.1','N8N_RUNNERS_BROKER_PORT':'5690','N8N_DIAGNOSTICS_ENABLED':'false','N8N_VERSION_NOTIFICATIONS_ENABLED':'false','N8N_TEMPLATES_ENABLED':'false','N8N_PERSONALIZATION_ENABLED':'false','N8N_RUNNERS_ENABLED':'false','N8N_BLOCK_ENV_ACCESS_IN_NODE':'false','NODE_FUNCTION_ALLOW_BUILTIN':'crypto','NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost','HTTP_PROXY':'','HTTPS_PROXY':'','http_proxy':'','https_proxy':'','NODE_ENV':'production','N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS':'false',
'GOOGLE_SHEETS_ID':'sheet1','TWILIO_ACCOUNT_SID':'AC','TWILIO_AUTH_TOKEN':'tok','TWILIO_PHONE_NUMBER':'+15550000000','BUSINESS_NAME':'Example Business','BUSINESS_PHONE':'+15555550100','OWNER_PHONE':'+15555550101','OWNER_EMAIL':'o@x.co','SMTP_FROM_EMAIL':'a@x.co','BOOKING_LINK':'https://cal.example/b','ENFORCE_TWILIO_SIG':'true','TWILIO_WEBHOOK_URL':'https://pub.example/webhook/in','WORKFLOW2_WEBHOOK_URL':'http://127.0.0.1:5679/webhook/fu'}
n=[R+'/node_modules/.bin/n8n']; log=open(H+'/log','w')
for a in(['import:credentials','--input='+H+'/c.json'],['import:workflow','--input='+H+'/w.json']): 
    r=subprocess.run(n+a,env=E,capture_output=True,text=True); log.write(r.stdout+r.stderr); 
    if r.returncode: print(a,r.stdout[-500:],r.stderr[-500:])
import sqlite3
d=sqlite3.connect(H+'/.n8n/database.sqlite'); v,nn,cc=d.execute('select versionId,nodes,connections from workflow_entity').fetchone()
d.execute("insert or ignore into workflow_history(versionId,workflowId,authors,nodes,connections,createdAt,updatedAt,autosaved) values(?,?,?,?,?,datetime(),datetime(),0)",(v,'wf1','t',nn,cc)); d.execute('update workflow_entity set active=1,activeVersionId=versionId'); d.commit(); d.close()
mock=subprocess.Popen(['node',R+'/mock_services.js']); srv=subprocess.Popen(n+['start'],env=E,stdout=log,stderr=log)
op=U.build_opener(U.ProxyHandler({}))
def call(u,d=None,h={}):
    try: return op.open(U.Request(u,data=d,headers=h),timeout=20).read().decode()
    except Exception as e: return 'ERR '+str(e)
M='http://127.0.0.1:9911'; st=lambda:json.loads(call(M+'/state'))
def post(p,o): return call(M+p,json.dumps(o).encode(),{'content-type':'application/json'})
def text(frm,msg,bad=False):
    d={'From':frm,'To':'+15550000000','Body':msg,'MessageSid':'SM1'}
    s=E['TWILIO_WEBHOOK_URL']+''.join(k+d[k] for k in sorted(d)); g=base64.b64encode(hmac.new(b'tok',s.encode(),hashlib.sha1).digest()).decode()
    return call('http://127.0.0.1:5679/webhook/in',Q.urlencode(d).encode(),{'x-twilio-signature':'bad' if bad else g,'content-type':'application/x-www-form-urlencoded'})
for i in range(90):
    if 'ok' in call('http://127.0.0.1:5679/healthz/readiness'): break
    time.sleep(1)
time.sleep(3); res=[]
if 'ERR' in text('+1','x',True): print('SETUP PROBLEM',text('+1','x',True)); srv.kill(); mock.kill(); sys.exit(1)
time.sleep(2)
A='+17135550'; i=[100]
def ph(): i[0]+=1; return A+str(i[0])
def rows(s,t,p): 
    h=s['S'][t][0]; return [dict(zip(h,r)) for r in s['S'][t][1:] if str(r[h.index('phone')] if len(r)>h.index('phone') else '').lstrip('+')==p.lstrip('+')]
def T(name,fn):
    post('/reset',{}); 
    try: ok,info=fn()
    except Exception as e: ok,info=False,'exc '+repr(e)
    res.append((name,bool(ok),info)); print('PASS' if ok else 'FAIL',name,'' if ok else '| '+str(info)[:260],flush=True)
to=lambda s,p:[m for m in s['sms'] if m.get('To')==p]
seedrow={'phone':'+19995550000','opted_out_at':'x'}
def seed(): post('/seed',{'opt_outs':[seedrow]})
def t1():
    p=ph(); text(p,'My AC died, need someone today. Sam Lee'); time.sleep(4); s=st(); return len(to(s,p))==1 and 'cal.example' in to(s,p)[0]['Body'],s['sms']
def t2():
    seed(); p=ph(); text(p,'My AC died, need someone today. Sam Lee'); time.sleep(4); s=st(); return len(to(s,p))==1 and 'cal.example' in to(s,p)[0]['Body'],s['sms']
def t3():
    seed(); p=ph(); text(p,'My AC died, need someone today. Sam Lee'); time.sleep(4); s=st(); o=to(s,'+15555550101'); return len(o)==1 and 'Sam Lee' in o[0]['Body'] and p in o[0]['Body'] and len(s['mail'])==1 and '92/100' in s['mail'][0],[o,s['mail']]
def t4():
    seed(); p=ph(); text(p,'My AC died, need someone today. Sam Lee'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(r)==1 and r[0]['name']=='Sam Lee' and r[0]['status']=='contacted_high' and str(r[0]['intent_score'])=='92',s['S']['leads'][1:]
def t5():
    seed(); p=ph(); text(p,'How much for a tune up'); time.sleep(10); s=st(); m=to(s,p); r=rows(s,'leads',p); return len(m)==2 and 'Which day' in m[0]['Body'] and 'following up' in m[1]['Body'] and len(r)==1 and r[0]['status']=='follow_up_sent',[m,r,s['S']['error_log'][1:]]
def t6():
    seed(); p=ph(); text(p,'How much for a tune up'); time.sleep(.9); text(p,'STOP'); time.sleep(10); s=st(); return not any('following up' in m['Body'] for m in to(s,p)) and any('unsubscribed' in m['Body'] for m in to(s,p)) and len(rows(s,'opt_outs',p))==1,s['sms']
def t7():
    seed(); p=ph(); text(p,'STOP'); time.sleep(3); text(p,'My AC died, need someone today'); time.sleep(4); s=st(); return not any('cal.example' in m['Body'] for m in to(s,p)) and not s['claude'],s['sms']
def t8():
    seed(); p=ph(); text(p,'STOP'); time.sleep(2); text(p,'STOP'); time.sleep(2); text(p,'START'); time.sleep(3); s=st(); return len(rows(s,'opt_outs',p))==0 and any('resubscribed' in m['Body'] for m in to(s,p)),[s['S']['opt_outs'],s['sms']]
def t9():
    seed(); p=ph(); text(p,'can you help with my AC today'); time.sleep(4); s=st(); return len(s['claude'])==1 and any('cal.example' in m['Body'] for m in to(s,p)),s['sms']
def t10():
    seed(); p=ph(); text(p,'HELP'); time.sleep(3); s=st(); return any('For help' in m['Body'] for m in to(s,p)) and not s['claude'],s['sms']
def t11():
    seed(); p=ph(); text(p,'just looking around'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(r)==1 and r[0]['status']=='low_priority' and not to(s,p),r
def t12():
    seed(); p=ph(); text(p,'spam spam'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(r)==1 and str(r[0]['intent_score'])=='0' and not to(s,p),r
def t13():
    seed(); p=ph(); text(p,'fence repair today'); time.sleep(4); s=st(); return any('cal.example' in m['Body'] for m in to(s,p)),s['sms']
def t14():
    seed(); p=ph(); text(p,'garble'); time.sleep(4); s=st(); return any('in touch shortly' in m['Body'] for m in to(s,p)) and any(p in m['Body'] for m in to(s,'+15555550101')) and len(rows(s,'error_log',p))==1,[s['sms'],s['S']['error_log'][1:]]
def t15():
    seed(); post('/fail',{'claude':'500'}); p=ph(); text(p,'tune up price'); time.sleep(10); s=st(); return any('in touch shortly' in m['Body'] for m in to(s,p)) and len(rows(s,'error_log',p))==1 and len(s['claude'])==3,[len(s['claude']),s['sms'],s['S']['error_log'][1:]]
def t16():
    seed(); p=ph(); post('/seed',{'leads':[{'id':'old','timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ'),'phone':p,'status':'follow_up_scheduled','notes':'n0'}]}); text(p,'tuesday works'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(r)==1 and 'tuesday works' in r[0]['notes'] and not s['claude'],[r,len(s['claude'])]
def t17():
    seed(); p=ph(); text(p,'one today'); time.sleep(5); text(p,'two today'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(s['claude'])==1 and len(to(s,p))==1 and len(r)==1 and r[0]['notes']=='',[len(s['claude']),r]
def t18():
    seed(); p=ph(); text(p,'My AC died today',bad=True); time.sleep(3); s=st(); return not s['sms'] and not s['claude'],[s['sms'],len(s['claude'])]
def t19():
    seed(); p=ph(); post('/fail',{'sheets':'opt_outs'}); text(p,'My AC died today'); time.sleep(4); s=st(); return not to(s,p),s['sms']
def t20():
    seed(); p=ph(); text(p,'=IMPORTXML("http://x") today'); time.sleep(4); s=st(); r=rows(s,'leads',p); return len(r)==1 and r[0]['phone']==p,r
def t21():
    seed(); p='+447911123456'; text(p,'need AC today'); time.sleep(4); s=st(); return not to(s,p) and not s['claude'],s['sms']
for n,f in [('First lead ever, empty opt-out sheet',t1),('Ready to book: gets booking link',t2),('Owner gets SMS and email with the lead details',t3),('Ready-to-book lead saved with name, score, status',t4),('Undecided: question now, follow-up later, status updated',t5),('STOP before the follow-up cancels it',t6),('Opted-out person is never texted a reply',t7),('STOP twice then START resubscribes cleanly',t8),('"can you help with my AC" is a lead, not a HELP request',t9),('HELP alone gets help text',t10),('Low score is logged, not texted',t11),('Score of 0 stays 0',t12),('JSON wrapped in code fences still parses',t13),('Unreadable AI answer: fallback text, owner told, error logged',t14),('AI down: 3 tries, then fallback and log',t15),('Repeat message within 7 days added to notes, no new AI call',t16),('Second text within 60 seconds is rate limited',t17),('Forged webhook rejected',t18),('Opt-out list unreadable: does not text',t19),('Phone number stored exactly, text not run as a formula',t20),('Non-US number ignored',t21)]: T(n,f)
n_ok=sum(r[1] for r in res); print(n_ok,'/',len(res),'passed')
srv.terminate(); mock.terminate(); sys.exit(n_ok!=len(res))
