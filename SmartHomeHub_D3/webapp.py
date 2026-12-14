"""Local browser UI for SmartHomeHub. Python standard library; no web dependencies.

Every mutation calls the existing application transaction/validation layer.
Bound exclusively to IPv4 loopback. POSTs require a per-launch CSRF token and
same-origin Host/Origin; the service is for a local presentation, not deployment.
"""
import argparse
from datetime import date, datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import math
from pathlib import Path
import secrets
import sqlite3
import threading
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser
import smarthomehub as db

E = lambda value: escape('' if value is None else str(value), quote=True)
META = {
 'DEVICE': ('devices','Device','DID'), 'RULE': ('rules','Rule','RID'),
 'ACTION': ('actions','Action','AID'), 'TRIGGER': ('triggers','Trigger','TID'),
 'CUSTOMER': ('customers','Customer','CID'), 'HUB': ('hubs','Hub','HID'),
 'PLAN': ('plans','Plan','PID'), 'EVENT': ('events','Event','EID'),
 'READING': ('readings','Reading','ReadID'),
}
PAGES = {v[0]:k for k,v in META.items()}
FOREIGN = {'HID':('HUB','Location'), 'CID':('CUSTOMER','Name'),
           'PID':('PLAN','PName'), 'DID':('DEVICE','DevName'),
           'RID':('RULE','RName'), 'AID':('ACTION','ActionType'),
           'TID':('TRIGGER','Condition')}
OPTIONS = {'Status':['Online','Offline','Maintenance'],
           'Category':['Lighting','Security','Climate','Energy','Sensors']}
CSS = '''
:root{font-family:Arial,Helvetica,sans-serif;color:#172439;background:#f4f6fa;font-size:15px}
*{box-sizing:border-box}body{margin:0}a{color:#155c9e;text-decoration:none}a:hover{text-decoration:underline}
aside{position:fixed;width:232px;height:100vh;background:#12283c;color:#e4edf4;padding:30px 20px;overflow:auto}
.brand{font-size:22px;font-weight:750;letter-spacing:-.7px;color:white}.brand span{color:#77d6c4}
.sub{font-size:12px;color:#a7bacb;margin:8px 0 35px}.navlabel{font-size:10px;text-transform:uppercase;letter-spacing:1.7px;color:#8ca6bb;margin:22px 12px 9px}
nav a{display:block;color:#d4e0eb;padding:10px 12px;border-radius:7px;margin:3px 0;font-size:14px}nav a.active{background:#244a61;color:#fff;border-left:3px solid #77d6c4}nav a:hover{background:#203e54;text-decoration:none}
main{margin-left:232px;padding:30px 38px 50px;max-width:1700px}.topline{display:flex;justify-content:space-between;font-size:12px;color:#62758c;margin-bottom:32px}.pill{color:#15745e;background:#e0f2ec;padding:5px 10px;border-radius:20px}
h1{font-size:30px;letter-spacing:-.8px;margin:0 0 9px}h2{font-size:18px;margin:0 0 16px}.intro{color:#63738b;line-height:1.5;margin:0 0 25px}.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:20px}
.btn,button{display:inline-block;background:#155c9e;color:white;border:0;border-radius:7px;padding:10px 15px;font:inherit;font-size:13px;cursor:pointer;text-decoration:none}.btn:hover,button:hover{background:#104a80;text-decoration:none}.secondary{background:#e8eef5;color:#274461}.secondary:hover{background:#dbe5f0}.danger{background:#a33139;color:white}.danger:hover{background:#88252b}.small{font-size:12px;padding:6px 10px}
.card{background:white;border:1px solid #e0e6ee;border-radius:12px;padding:23px;margin-bottom:22px}.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}.stat{font-size:32px;font-weight:bold;margin:10px 0}.muted{color:#68798f;font-size:13px;line-height:1.6}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:#586d83;background:#f5f7fa;font-size:11px;text-transform:uppercase;letter-spacing:.3px}td,th{padding:13px 12px;border-bottom:1px solid #e7ecf2;vertical-align:top}td{max-width:340px;overflow-wrap:anywhere}td.ops{white-space:nowrap}.ops a{margin-right:10px}tr:last-child td{border-bottom:0}.notice{padding:15px 18px;border-radius:8px;margin-bottom:22px;background:#e0f2ec;color:#155d4d;line-height:1.5}.error{background:#fce9e9;color:#822d35}
form.editor{max-width:800px}.fields{display:grid;grid-template-columns:1fr 1fr;gap:18px}label{display:block;color:#38516b;font-size:13px;font-weight:600;margin-bottom:8px}input,select,textarea{width:100%;padding:10px 12px;border:1px solid #c7d3df;border-radius:6px;background:white;color:#172439;font:inherit;font-size:14px}textarea{min-height:82px}.field{min-width:0}form .toolbar{margin-top:24px}input[type=checkbox]{width:auto}code{font-size:12px;background:#edf1f6;padding:3px 5px;border-radius:3px}.reportnav{display:flex;gap:7px;flex-wrap:wrap;margin:18px 0}.query{white-space:pre-wrap;font-size:12px;line-height:1.6;color:#34506c}details{margin-top:20px}summary{cursor:pointer;color:#155c9e;font-size:13px}footer{font-size:11px;color:#7b8b9e;margin-top:24px}
@media(max-width:900px){aside{position:relative;width:100%;height:auto;padding:20px}.sub,.navlabel{display:none}nav{display:flex;flex-wrap:wrap}nav a{font-size:12px;padding:7px}.brand{font-size:20px}main{margin:0;padding:23px}.grid{grid-template-columns:repeat(2,1fr)}.fields{grid-template-columns:1fr}}
'''

def url(path='/', **params):
    return path + ('?' + urlencode(params) if params else '')

def link(label, path='/', cls='btn', **params):
    return f'<a class="{E(cls)}" href="{E(url(path,**params))}">{E(label)}</a>'

def table(cursor, actions=None):
    names = [x[0] for x in cursor.description]
    rows = cursor.fetchall()
    if not rows: return '<p class="muted">No matching records.</p>'
    out = '<div class="scroll"><table><thead><tr>' + ''.join(f'<th>{E(n)}</th>' for n in names)
    if actions: out += '<th>Manage</th>'
    out += '</tr></thead><tbody>'
    for row in rows:
        out += '<tr>' + ''.join(f'<td>{E(v) if v is not None else "<span class=muted>NULL</span>"}</td>' for v in row)
        if actions: out += '<td class="ops">'+actions(row)+'</td>'
        out += '</tr>'
    return out + '</tbody></table></div>'

class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, address, database):
        self.database = Path(database).resolve()
        self.token = secrets.token_urlsafe(32)
        super().__init__(address, Handler)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # A browser presentation needs no console traffic.

    def send_html(self, content, status=200):
        raw = content.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def safe_host(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def shell(self, title, body, page='', message='', error=False):
        nav=''
        for label, items in [('Overview',[('dashboard','Dashboard')]),('Device & event management',[('devices','Devices'),('events','Events'),('readings','Readings')]),('Rule & automation management',[('rules','Rules'),('actions','Actions'),('triggers','Triggers')]),('Customer & subscription',[('customers','Customers'),('hubs','Hubs & subscriptions'),('plans','Service plans')]),('Insights',[('reports','Reports'),('validation','Database validation')])]:
            nav+=f'<div class="navlabel">{E(label)}</div>'
            for key,name in items:
                nav+=f'<a class="{"active" if page==key else ""}" href="{E(url(page=key))}">{E(name)}</a>'
        notice=f'<div role="alert" class="notice{" error" if error else ""}">{E(message)}</div>' if message else ''
        return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+f'<title>{E(title)} | SmartHomeHub</title><style>{CSS}</style></head><body><aside><div class="brand">SmartHome<span>Hub</span></div><div class="sub">CS 631 · Group 2</div><nav>{nav}</nav></aside><main><div class="topline"><span>SMART HOME MANAGEMENT</span><span class="pill">Local database connected</span></div><h1>{E(title)}</h1>{notice}{body}<footer>SmartHomeHub · CS 631 · Group 2 · Local demonstration application</footer></main></body></html>'

    def token_input(self):
        return f'<input type="hidden" name="csrf" value="{E(self.server.token)}">'

    def input(self, conn, name, value='', optional=False, label=None):
        label = label or name
        req='' if optional else ' required'
        if name in FOREIGN:
            tab,desc=FOREIGN[name]
            key=name
            opts='<option value="">Choose...</option>' if not optional else '<option value="">None</option>'
            for row in conn.execute(f'SELECT {db.quote(key)}, {db.quote(desc)} FROM {db.quote(tab)} ORDER BY 1'):
                selected=' selected' if str(row[0])==str(value) else ''
                opts+=f'<option value="{E(row[0])}"{selected}>{E(row[0])} · {E(row[1])}</option>'
            widget=f'<select id="{E(name)}" name="{E(name)}"{req}>{opts}</select>'
        elif name in OPTIONS or name=='subtype':
            opts=OPTIONS.get(name,['Generic',*db.SUBTYPES])
            widget=f'<select id="{E(name)}" name="{E(name)}">'+''.join(f'<option{" selected" if str(v)==str(value) else ""}>{E(v)}</option>' for v in opts)+'</select>'
        elif name in ('Description','Condition'):
            widget=f'<textarea id="{E(name)}" name="{E(name)}"{req}>{E(value)}</textarea>'
        else:
            kind='date' if name=='Date' else 'number' if name in ('Cost','Value','ViewField','BatteryLevel','MinTemp','MaxTemp') else 'text'
            extra=' step="any"' if kind=='number' else ''
            if name in ('Cost','BatteryLevel'): extra+=' min="0"'
            if name=='BatteryLevel': extra+=' max="100"'
            if name=='ViewField': extra+=' min="0.00001" max="360"'
            if name=='TimeStamp': extra+=' placeholder="YYYY-MM-DD HH:MM:SS"'
            widget=f'<input id="{E(name)}" name="{E(name)}" type="{kind}" value="{E(value)}"{extra}{req}>'
        return f'<div class="field"><label for="{E(name)}">{E(label)}</label>{widget}</div>'

    def record(self, conn, tab, params):
        if tab not in META: raise ValueError('Unknown entity')
        key=META[tab][2]
        ident=int(params.get('id','0'))
        if tab in ('EVENT','READING'):
            did=int(params.get('did','0'))
            row=conn.execute(f'SELECT * FROM {tab} WHERE DID=? AND {key}=?',(did,ident)).fetchone()
            if row is None: raise ValueError('Record does not exist')
            return row
        return db.require(conn,tab,key,ident)

    def editor(self, conn, params, new=False, error='', supplied=None):
        tab=params.get('table','');page,label,key=META[tab]
        old={} if new else dict(self.record(conn,tab,params))
        if supplied is not None:old.update(supplied)
        defaults={'Date':date.today().isoformat(),'TimeStamp':datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),'Status':'Online','Category':'Lighting','DID':params.get('did',''),'HID':params.get('hid','')}
        fields=[]
        for col in db.columns(conn,tab):
            name=col['name']
            if col['pk'] and not (new and name=='DID' and tab in ('EVENT','READING')):continue
            optional=(tab=='TRIGGER' and name=='DID') or (tab=='DEVICE' and name=='Description')
            fields.append(self.input(conn,name,old.get(name,defaults.get(name,'')),optional))
        if new and tab=='CUSTOMER':
            fields += [self.input(conn,'Location',old.get('Location',''),label='First hub location'),self.input(conn,'PID',old.get('PID',''),label='First hub plan (PID)'),self.input(conn,'Date',old.get('Date',defaults['Date']),label='Hub installation date')]
        if new and tab=='RULE':
            fields += [self.input(conn,'DID',old.get('DID',''),label='Action device (DID)'),self.input(conn,'ActionType',old.get('ActionType','')),self.input(conn,'Condition',old.get('Condition',''))]
        if new and tab in ('ACTION','TRIGGER'):
            fields.append(self.input(conn,'RID',old.get('RID',''),label='Attach to rule (RID)'))
        hidden=self.token_input()+f'<input type="hidden" name="op" value="{"create" if new else "update"}"><input type="hidden" name="table" value="{E(tab)}"><input type="hidden" name="id" value="{E(params.get("id",""))}"><input type="hidden" name="did" value="{E(params.get("did",""))}">'
        helptext='Enter the record details. A failed validation leaves the database unchanged.'
        if new and tab=='RULE':helptext='Creates the rule, its first action, and its first trigger together. The first trigger has no device; edit it afterward to attach one.'
        if new and tab=='CUSTOMER':helptext='Creates the customer and required first hub together.'
        body=f'<p class="intro">{helptext}</p><div class="card"><form class="editor" method="post" action="/save">{hidden}<div class="fields">'+''.join(fields)+'</div><div class="toolbar"><button>Save '+E(label.lower())+'</button>'+link('Cancel',cls='btn secondary',page=page)+'</div></form></div>'
        return self.shell(('Add ' if new else 'Edit ')+label,body,page,error,True)

    def do_GET(self):
        if not self.safe_host(): self.send_html('Invalid host',403);return
        parsed=urlsplit(self.path)
        q={k:v[0] for k,v in parse_qs(parsed.query,keep_blank_values=True).items()}
        if parsed.path=='/favicon.ico': self.send_response(204);self.end_headers();return
        conn=db.connect(self.server.database)
        try:
            if parsed.path in ('/new','/edit'):
                html=self.editor(conn,q,new=parsed.path=='/new')
            elif parsed.path=='/delete':
                tab=q.get('table',''); row=self.record(conn,tab,q);page,label,key=META[tab]
                body='<p class="intro">Review this record before deleting it. Related records may be removed by cascading foreign keys. Required relationships are checked before saving.</p><div class="card">'
                body+='<p>'+E(dict(row))+'</p><form method="post" action="/save">'+self.token_input()
                for k,v in dict(op='delete',table=tab,id=q.get('id',''),did=q.get('did','')).items():body+=f'<input type="hidden" name="{E(k)}" value="{E(v)}">'
                body+='<label><input type="checkbox" name="confirmed" value="yes" required> I confirm this deletion.</label><div class="toolbar"><button class="danger">Delete record</button>'+link('Cancel',cls='btn secondary',page=page)+'</div></form></div>'
                html=self.shell('Delete '+label,body,page)
            elif parsed.path=='/links':
                rid=int(q.get('rid','0'));rule=db.require(conn,'RULE','RID',rid)
                body='<p class="intro">'+E(rule['RName'])+' · Shared actions and triggers may belong to several rules.</p>'
                for tab,key,junction in [('ACTION','AID','EXECUTES'),('TRIGGER','TID','IS_ACTIVATED_BY')]:
                    body+=f'<div class="card"><h2>{E(tab.title())} associations</h2>'
                    cur=conn.execute(f'SELECT X.* FROM {db.quote(tab)} X JOIN {junction} J ON X.{key}=J.{key} WHERE J.RID=? ORDER BY X.{key}',(rid,))
                    def unlink(row,key=key,junction=junction):
                        return '<form method="post" action="/save">'+self.token_input()+f'<input type="hidden" name="op" value="unlink"><input type="hidden" name="RID" value="{rid}"><input type="hidden" name="junction" value="{junction}"><input type="hidden" name="value" value="{row[key]}"><button class="secondary small">Unlink</button></form>'
                    body+=table(cur,unlink)
                    body+='<form method="post" action="/save">'+self.token_input()+f'<input type="hidden" name="op" value="link"><input type="hidden" name="RID" value="{rid}"><input type="hidden" name="junction" value="{junction}"><div class="toolbar">'+self.input(conn,key)+'<button>Link existing '+tab.lower()+'</button></div></form></div>'
                html=self.shell('Rule associations',body,'rules',q.get('message',''),q.get('error')=='1')
            elif parsed.path=='/subtype':
                did=int(q.get('did','0'));dev=db.require(conn,'DEVICE','DID',did)
                values={};sub='Generic'
                for t in db.SUBTYPES:
                    row=conn.execute(f'SELECT * FROM {t} WHERE DID=?',(did,)).fetchone()
                    if row:values.update(dict(row));sub=t
                fields=self.input(conn,'subtype',sub)
                for n in ['Resolution','ViewField','LockType','BatteryLevel','MinTemp','MaxTemp']:fields+=self.input(conn,n,values.get(n,''),True)
                body='<p class="intro">'+E(dev['DevName'])+' · Fill only the fields for the selected subtype. Generic clears subtype membership. Changes are atomic.</p><div class="card"><form class="editor" method="post" action="/save">'+self.token_input()+f'<input type="hidden" name="op" value="subtype"><input type="hidden" name="DID" value="{did}"><div class="fields">{fields}</div><p class="muted">Camera: Resolution, ViewField (degrees). Lock: LockType, BatteryLevel (%). Thermostat: MinTemp and MaxTemp (°C).</p><div class="toolbar"><button>Save subtype</button>'+link('Cancel',cls='btn secondary',page='devices')+'</div></form></div>'
                html=self.shell('Device subtype',body,'devices')
            elif parsed.path=='/':html=self.page(conn,q)
            else:self.send_html(self.shell('Page not found',link('Dashboard')) ,404);return
            self.send_html(html)
        except (ValueError,KeyError,sqlite3.Error) as ex:
            self.send_html(self.shell('Unable to open page',link('Dashboard'),message=str(ex),error=True),400)
        finally:conn.close()

    def page(self,conn,q):
        page=q.get('page','dashboard');body='';title='Dashboard'
        if page=='dashboard':
            body='<p class="intro">Manage your connected homes, automation definitions, and subscriptions.</p><div class="grid">'
            for tab,name in [('CUSTOMER','Customers'),('HUB','Connected hubs'),('DEVICE','Devices'),('RULE','Automation rules')]:
                count=conn.execute(f'SELECT COUNT(*) FROM {tab}').fetchone()[0]
                body+=f'<div class="card"><div class="muted">{name}</div><div class="stat">{count}</div>'+link('View '+name.lower(),cls='',page=META[tab][0])+'</div>'
            body+='</div><div class="card"><h2>Presentation workspace</h2><p class="muted">Use the menus to create and update records, demonstrate relationship constraints, and run the required reports. Every successful change is saved to the local database.</p><div class="toolbar">'+link('Manage devices',page='devices')+link('View reports',cls='btn secondary',page='reports')+link('Validate database',cls='btn secondary',page='validation')+'</div></div>'
            body+='<div class="card"><h2>Recent device events</h2>'+table(conn.execute('SELECT E.DID,D.DevName,E.TimeStamp,E.Description FROM EVENT E JOIN DEVICE D ON D.DID=E.DID ORDER BY E.TimeStamp DESC,E.DID,E.EID DESC LIMIT 6'))+'</div>'
            body+='<details><summary>Session controls</summary><p class="muted">Closing a browser tab leaves the local application running. Use this button to stop it.</p><form method="post" action="/save">'+self.token_input()+'<input type="hidden" name="op" value="shutdown"><button class="secondary">Stop application</button></form></details>'
        elif page in PAGES:
            tab=PAGES[page];_,label,key=META[tab];title={'hubs':'Hubs & subscriptions','plans':'Service plans'}.get(page,label+'s')
            body='<p class="intro">'+{'customers':'Customer status is derived from ownership of a hub with a valid current plan.','rules':'Manage automation definitions and their shared action/trigger associations.','hubs':'Each hub belongs to one customer and subscribes to one current plan.','events':'Device event history. Timestamps use UTC: YYYY-MM-DD HH:MM:SS.','readings':'Sensor readings. Timestamps use UTC: YYYY-MM-DD HH:MM:SS.'}.get(page,'Browse records or use the forms to add, edit, and delete.')+'</p>'
            body+='<div class="toolbar">'+link('Add '+label.lower(),'/new',table=tab)+'</div>'
            conditions=[];args=[]
            if page=='devices':
                term=q.get('q','');body+='<form class="toolbar" method="get"><input type="hidden" name="page" value="devices"><input name="q" aria-label="Search devices" placeholder="Search name, status or category" style="max-width:340px" value="'+E(term)+'"><button class="secondary">Search</button></form>'
                conditions=['(DevName LIKE ? OR Status LIKE ? OR Category LIKE ?)'];args=['%'+term+'%']*3
            if page in ('events','readings') and q.get('did'):conditions=['DID=?'];args=[int(q['did'])]
            if page=='rules':
                customer_id = q.get('CID', q.get('cid', ''))
                body+='<form class="toolbar" method="get"><input type="hidden" name="page" value="rules">'+self.input(conn,'CID',customer_id,True,label='Filter by customer')+'<button class="secondary">Filter</button></form>'
                if customer_id:
                    conditions=['HID IN (SELECT HID FROM HUB WHERE CID=?)']
                    args=[int(customer_id)]
            sql=f'SELECT * FROM {db.quote(tab)}'
            if page=='customers':sql="SELECT C.*,CASE WHEN EXISTS(SELECT 1 FROM HUB H JOIN PLAN P ON P.PID=H.PID WHERE H.CID=C.CID) THEN 'Active' ELSE 'Inactive' END AS CustomerStatus FROM CUSTOMER C"
            if conditions:sql+=' WHERE '+' AND '.join(conditions)
            sql+=' ORDER BY 1'+(',2' if tab in ('EVENT','READING') else '')
            def ops(row):
                params=dict(table=tab,id=row[key])
                if tab in ('EVENT','READING'):params['did']=row['DID']
                links=link('Edit','/edit',cls='',**params)+link('Delete','/delete',cls='',**params)
                if tab=='DEVICE':links+=link('Subtype','/subtype',cls='',did=row['DID'])+link('Events',cls='',page='events',did=row['DID'])+link('Readings',cls='',page='readings',did=row['DID'])
                if tab=='RULE':links+=link('Associations','/links',cls='',rid=row['RID'])
                return links
            body+='<div class="card">'+table(conn.execute(sql,args),ops)+'</div>'
        elif page=='reports':
            title='Reports';number=int(q.get('report','1'))
            if number not in range(1,8):raise ValueError('Unknown report')
            body='<p class="intro">Run the five required reports and two additional billing summaries against the current database.</p><div class="reportnav">'
            for i,name in enumerate(db.REPORT_NAMES,1):body+=link(str(i)+'. '+name,cls='btn'+('' if i==number else ' secondary'),page='reports',report=i)
            body+='</div><div class="card"><h2>'+E(db.REPORT_NAMES[number-1])+'</h2>'+table(db.report(conn,number))
            sqls=[s.strip() for s in (db.BASE/'sql/reports.sql').read_text().split(';') if s.strip()]
            body+='<details><summary>Show report SQL</summary><pre class="query">'+E(sqls[number-1])+';</pre></details></div>'
        elif page=='validation':
            title='Database validation';errors=db.validate_database(conn)
            body='<p class="intro">Check integrity, foreign keys, minimum participation, and disjoint device subtypes.</p><div class="notice'+(' error' if errors else '')+'">'+E('; '.join(errors) if errors else 'Validation: PASS. All integrity and business-rule checks passed.')+'</div><div class="card"><h2>Table counts</h2>'
            body+='<table><thead><tr><th>Relation</th><th>Rows</th></tr></thead><tbody>'+''.join(f'<tr><td>{t}</td><td>{conn.execute(f"SELECT COUNT(*) FROM {db.quote(t)}").fetchone()[0]}</td></tr>' for t in db.TABLES)+'</tbody></table></div>'
        else:raise ValueError('Unknown page')
        return self.shell(title,body,page,q.get('message',''),q.get('error')=='1')

    def do_POST(self):
        if self.path!='/save' or not self.safe_host():self.send_html('Invalid request',403);return
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://127.0.0.1:{self.server.server_port}':self.send_html('Invalid origin',403);return
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<1 or length>65536:raise ValueError()
            values={k:v[0] for k,v in parse_qs(self.rfile.read(length).decode(),keep_blank_values=True).items()}
        except (ValueError,UnicodeError):self.send_html('Invalid form',400);return
        if not secrets.compare_digest(values.get('csrf',''),self.server.token):self.send_html('Invalid session. Reload the page.',403);return
        if values.get('op')=='shutdown':
            self.send_html(self.shell('Application stopped','<p class="intro">Your changes are saved. You can close this tab and launch the application again when needed.</p>'))
            threading.Thread(target=self.server.shutdown,daemon=True).start();return
        conn=db.connect(self.server.database)
        target=dict(page='dashboard');path='/'
        try:
            with db.transaction(conn):target,path=self.mutate(conn,values)
            target['message']='Saved. All integrity checks passed.'
        except (ValueError,KeyError,sqlite3.Error) as ex:
            # Preserve form input on failed create/update for convenient corrections.
            if values.get('op') in ('create','update') and values.get('table') in META:
                params=dict(table=values['table'],id=values.get('id',''),did=values.get('did',''))
                try:self.send_html(self.editor(conn,params,values['op']=='create',str(ex),values),400);return
                except (ValueError,KeyError,sqlite3.Error):pass
            if values.get('op') in ('link','unlink'):
                target=dict(rid=values.get('RID',''));path='/links'
            elif values.get('table') in META:target=dict(page=META[values['table']][0])
            elif values.get('op')=='subtype':target=dict(page='devices')
            target.update(message='Not saved. '+str(ex),error='1')
        finally:conn.close()
        self.send_response(303);self.send_header('Location',url(path,**target));self.end_headers()

    def mutate(self,conn,v):
        op=v['op']
        if op in ('link','unlink'):
            junction=v['junction']
            if junction not in ('EXECUTES','IS_ACTIVATED_BY'):raise ValueError('Unknown association')
            key='AID' if junction=='EXECUTES' else 'TID'
            rid=int(v['RID']);value=int(v[key] if op=='link' else v['value'])
            if op=='link':db.insert(conn,junction,{'RID':rid,key:value})
            else:conn.execute(f'DELETE FROM {junction} WHERE RID=? AND {key}=?',(rid,value))
            return dict(rid=rid),'/links'
        if op=='subtype':
            sub=v['subtype'];fields={'S_CAMERA':['Resolution','ViewField'],'S_LOCK':['LockType','BatteryLevel'],'THERMOSTAT':['MinTemp','MaxTemp']}
            if sub not in ('Generic',*fields):raise ValueError('Unknown subtype')
            vals={name:self.convert(name,v.get(name,'')) for name in fields.get(sub,[])}
            db.change_subtype(conn,int(v['DID']),None if sub=='Generic' else sub,vals)
            return dict(page='devices'),'/'
        tab=v['table']
        if tab not in META:raise ValueError('Unknown entity')
        page,label,key=META[tab]
        if op=='delete':
            if v.get('confirmed')!='yes':raise ValueError('Confirm the deletion')
            self.record(conn,tab,v)
            if tab in ('EVENT','READING'):conn.execute(f'DELETE FROM {tab} WHERE DID=? AND {key}=?',(int(v['did']),int(v['id'])))
            else:db.delete_entity(conn,tab,key,int(v['id']))
        elif op in ('create','update'):
            vals={}
            for col in db.columns(conn,tab):
                name=col['name']
                if col['pk'] and not (op=='create' and name=='DID' and tab in ('EVENT','READING')):continue
                if name not in v:raise ValueError(name+' is required')
                vals[name]=None if tab=='TRIGGER' and name=='DID' and not v[name] else self.convert(name,v[name])
            if op=='update':
                self.record(conn,tab,v)
                if tab in ('EVENT','READING'):
                    conn.execute(f'UPDATE {tab} SET '+','.join(db.quote(n)+'=?' for n in vals)+f' WHERE DID=? AND {key}=?',(*vals.values(),int(v['did']),int(v['id'])))
                else:db.update(conn,tab,key,int(v['id']),vals)
            elif tab=='CUSTOMER':db.create_customer(conn,vals['Name'],vals['Address'],vals['Email'],v['Location'],int(v['PID']),v['Date'])
            elif tab=='RULE':db.create_rule(conn,vals['HID'],vals['RName'],int(v['DID']),v['ActionType'],v['Condition'])
            else:
                if tab in ('EVENT','READING'):vals[key]=conn.execute(f'SELECT COALESCE(MAX({key}),0)+1 FROM {tab} WHERE DID=?',(vals['DID'],)).fetchone()[0]
                ident=db.insert(conn,tab,vals)
                if tab in ('ACTION','TRIGGER'):
                    db.insert(conn,'EXECUTES' if tab=='ACTION' else 'IS_ACTIVATED_BY',{'RID':int(v['RID']),key:ident})
        else:raise ValueError('Unknown operation')
        return dict(page=page),'/'

    @staticmethod
    def convert(name,value):
        if name in ('DID','HID','CID','PID','RID','AID','TID'):return int(value)
        if name in ('Cost','Value','ViewField','BatteryLevel','MinTemp','MaxTemp'):
            number=float(value)
            if not math.isfinite(number):raise ValueError(name+' must be finite')
            return number
        return value.strip()

def main(argv=None):
    parser=argparse.ArgumentParser(description='SmartHomeHub local graphical application')
    parser.add_argument('--db',type=Path,default=db.BASE/'data/smarthomehub.db')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args(argv)
    if not args.db.exists():db.initialize(args.db)
    conn=db.connect(args.db)
    try:
        errors=db.validate_database(conn)
        if errors:raise db.BusinessRuleError('; '.join(errors))
    finally:conn.close()
    server=AppServer(('127.0.0.1',args.port),args.db)
    address=f'http://127.0.0.1:{server.server_port}'
    print('SmartHomeHub: '+address,flush=True)
    if not args.no_browser:threading.Timer(.25,lambda:webbrowser.open(address)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
