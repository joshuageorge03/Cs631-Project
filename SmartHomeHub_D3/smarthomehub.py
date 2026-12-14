"""CS 631 Group 2 - SmartHomeHub D3. Python standard library only.

All menu mutations use BEGIN IMMEDIATE, validate final business constraints,
and COMMIT together, or roll back together. No arbitrary SQL console is exposed.
"""
import argparse
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
import math
import sqlite3
import sys

BASE = Path(__file__).resolve().parent
TABLES = ('CUSTOMER','PLAN','HUB','RULE','DEVICE','ACTION','TRIGGER',
          'EXECUTES','IS_ACTIVATED_BY','READING','EVENT','S_CAMERA','S_LOCK','THERMOSTAT')
SUBTYPES = ('S_CAMERA','S_LOCK','THERMOSTAT')
REPORT_NAMES = ('Events per category per month','Average readings per device',
                'Top 10 event-generating devices','Highest monthly-cost customers',
                'Rules per customer','All customer monthly costs','Average monthly customer cost')

class BusinessRuleError(ValueError):
    pass

def connect(path):
    conn = sqlite3.connect(str(path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=5000')
    return conn

def validate_database(conn):
    """Database checks plus D2 minimum participation on BOTH sides of M:N."""
    errors = []
    checks = [
      ('Customer must own at least one hub',
       'SELECT CID FROM CUSTOMER C WHERE NOT EXISTS(SELECT 1 FROM HUB H WHERE H.CID=C.CID)'),
      ('Rule must execute at least one action',
       'SELECT RID FROM RULE R WHERE NOT EXISTS(SELECT 1 FROM EXECUTES E WHERE E.RID=R.RID)'),
      ('Rule must have at least one trigger',
       'SELECT RID FROM RULE R WHERE NOT EXISTS(SELECT 1 FROM IS_ACTIVATED_BY I WHERE I.RID=R.RID)'),
      ('Action must be attached to at least one rule',
       'SELECT AID FROM ACTION A WHERE NOT EXISTS(SELECT 1 FROM EXECUTES E WHERE E.AID=A.AID)'),
      ('Trigger must be attached to at least one rule',
       'SELECT TID FROM "TRIGGER" T WHERE NOT EXISTS(SELECT 1 FROM IS_ACTIVATED_BY I WHERE I.TID=T.TID)'),
      ('Device belongs to more than one subtype',
       'SELECT DID FROM (SELECT DID FROM S_CAMERA UNION ALL SELECT DID FROM S_LOCK '
       'UNION ALL SELECT DID FROM THERMOSTAT) GROUP BY DID HAVING COUNT(*)>1')]
    for message, sql in checks:
        ids = [r[0] for r in conn.execute(sql)]
        if ids: errors.append(f'{message}: {ids}')
    fk = list(conn.execute('PRAGMA foreign_key_check'))
    if fk: errors.append('Foreign key violations: ' + str([tuple(r) for r in fk]))
    check = conn.execute('PRAGMA integrity_check').fetchone()[0]
    if check != 'ok': errors.append('Database integrity: '+check)
    return errors

@contextmanager
def transaction(conn):
    conn.execute('BEGIN IMMEDIATE')
    try:
        yield
        errors = validate_database(conn)
        if errors: raise BusinessRuleError('; '.join(errors))
        conn.execute('COMMIT')
    except BaseException:
        if conn.in_transaction: conn.execute('ROLLBACK')
        raise

def initialize(path, force=False):
    """Create fresh database. Existing files are never overwritten implicitly."""
    path = Path(path)
    if path.exists():
        if not force: raise BusinessRuleError(f'{path} already exists. Use a different --db path or --reset-demo explicitly.')
        path.unlink()
    path.parent.mkdir(parents=True,exist_ok=True)
    conn = connect(path)
    try:
        conn.executescript('BEGIN IMMEDIATE;\n'+(BASE/'sql/schema.sql').read_text()+'\n'+(BASE/'sql/seed.sql').read_text())
        errors = validate_database(conn)
        if errors: raise BusinessRuleError('; '.join(errors))
        conn.execute('COMMIT')
    except BaseException:
        if conn.in_transaction: conn.execute('ROLLBACK')
        conn.close()
        path.unlink(missing_ok=True)
        raise
    conn.close()

def quote(name):
    # Identifiers come exclusively from the fixed D2 whitelist / PRAGMA schema.
    return '"'+name.replace('"','""')+'"'

def columns(conn, table):
    if table not in TABLES: raise ValueError('Unknown table')
    return list(conn.execute(f'PRAGMA table_info({quote(table)})'))

def insert(conn, table, values):
    allowed = {r['name'] for r in columns(conn,table)}
    if not values or not set(values)<=allowed: raise ValueError('Unknown/empty fields')
    names=','.join(quote(k) for k in values)
    marks=','.join('?' for _ in values)
    cur=conn.execute(f'INSERT INTO {quote(table)} ({names}) VALUES ({marks})',tuple(values.values()))
    return cur.lastrowid

def next_id(conn,table,key):
    if key not in {r['name'] for r in columns(conn,table)}: raise ValueError('Unknown key')
    return conn.execute(f'SELECT COALESCE(MAX({quote(key)}),0)+1 FROM {quote(table)}').fetchone()[0]

def require(conn,table,key,value):
    if key not in {r['name'] for r in columns(conn,table)}:raise ValueError('Unknown key')
    row=conn.execute(f'SELECT * FROM {quote(table)} WHERE {quote(key)}=?',(value,)).fetchone()
    if row is None: raise BusinessRuleError(f'{table} {value} does not exist')
    return row

def update(conn,table,key,value,changes):
    require(conn,table,key,value)
    if not changes:return
    cols=columns(conn,table);editable={r['name'] for r in cols if not r['pk']}
    if not set(changes)<=editable:raise ValueError('Keys cannot be edited')
    sets=','.join(quote(k)+'=?' for k in changes)
    conn.execute(f'UPDATE {quote(table)} SET {sets} WHERE {quote(key)}=?',(*changes.values(),value))

def cleanup_orphans(conn):
    # Only call after deleting a rule/customer/hub, to remove now-unshared items.
    conn.execute('DELETE FROM ACTION WHERE NOT EXISTS(SELECT 1 FROM EXECUTES E WHERE E.AID=ACTION.AID)')
    conn.execute('DELETE FROM "TRIGGER" WHERE NOT EXISTS(SELECT 1 FROM IS_ACTIVATED_BY I WHERE I.TID="TRIGGER".TID)')

def delete_entity(conn,table,key,value):
    require(conn,table,key,value)
    if table=='CUSTOMER':
        conn.execute('DELETE FROM RULE WHERE HID IN (SELECT HID FROM HUB WHERE CID=?)',(value,))
        cleanup_orphans(conn)
    elif table=='HUB':
        conn.execute('DELETE FROM RULE WHERE HID=?',(value,));cleanup_orphans(conn)
    conn.execute(f'DELETE FROM {quote(table)} WHERE {quote(key)}=?',(value,))
    if table=='RULE':cleanup_orphans(conn)

def create_customer(conn,name,address,email,location,plan_id,installed):
    cid=insert(conn,'CUSTOMER',dict(Name=name,Address=address,Email=email))
    hid=insert(conn,'HUB',dict(CID=cid,PID=plan_id,Location=location,Date=installed))
    return cid,hid

def create_rule(conn,hid,name,action_device,action_type,condition,trigger_device=None):
    rid=insert(conn,'RULE',dict(HID=hid,RName=name))
    aid=insert(conn,'ACTION',dict(DID=action_device,ActionType=action_type))
    tid=insert(conn,'TRIGGER',dict(DID=trigger_device,Condition=condition))
    insert(conn,'EXECUTES',dict(RID=rid,AID=aid))
    insert(conn,'IS_ACTIVATED_BY',dict(RID=rid,TID=tid))
    return rid,aid,tid

def change_subtype(conn,did,subtype,values):
    require(conn,'DEVICE','DID',did)
    if subtype not in (*SUBTYPES,None): raise ValueError('Unknown subtype')
    for table in SUBTYPES:conn.execute(f'DELETE FROM {table} WHERE DID=?',(did,))
    if subtype:insert(conn,subtype,dict(DID=did,**values))

def report(conn,number):
    if number not in range(1,8):raise ValueError('Unknown report')
    sqls=[s.strip() for s in (BASE/'sql/reports.sql').read_text().split(';') if s.strip()]
    return conn.execute(sqls[number-1])

def display(cursor):
    headers=[d[0] for d in cursor.description]
    rows=[[('NULL' if v is None else f'{v:.4f}'.rstrip('0').rstrip('.') if isinstance(v,float) else str(v)) for v in row] for row in cursor.fetchall()]
    if not rows:
        print('No matching records.');return
    widths=[min(64,max(len(h),*(len(r[i]) for r in rows))) for i,h in enumerate(headers)]
    print(' | '.join(h.ljust(widths[i]) for i,h in enumerate(headers)))
    print('-+-'.join('-'*w for w in widths))
    for row in rows:print(' | '.join(v[:widths[i]].ljust(widths[i]) for i,v in enumerate(row)))
    print(f'({len(rows)} row(s))')

def list_table(conn,table):
    columns(conn,table)
    display(conn.execute(f'SELECT * FROM {quote(table)} ORDER BY 1'))

def read(prompt,kind=str,optional=False,default=None):
    while True:
        text=input(prompt).strip()
        if text=='!':raise BusinessRuleError('Operation cancelled')
        if not text:
            if optional:return default
            print('A value is required. Enter ! to cancel.');continue
        try:
            value=kind(text)
            if kind==float and not math.isfinite(value):raise ValueError()
            return value
        except ValueError:print(f'Enter a valid {kind.__name__}.')

def read_date(prompt):
    while True:
        value=read(prompt)
        try:
            if date.fromisoformat(value).isoformat()!=value:raise ValueError()
            return value
        except ValueError:print('Use a real date in YYYY-MM-DD format.')

def read_timestamp():
    while True:
        value=read('TimeStamp [YYYY-MM-DD HH:MM:SS]: ')
        try:
            if datetime.strptime(value,'%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')!=value:raise ValueError()
            return value
        except ValueError:print('Use a real timestamp in YYYY-MM-DD HH:MM:SS format.')

def edit_form(conn,table,key):
    value=read(f'{key}: ',int);old=require(conn,table,key,value);changes={}
    print('Blank keeps the current value. Enter NULL only for an optional field.')
    for col in columns(conn,table):
        name=col['name']
        if col['pk']:continue
        text=input(f'{name} [{old[name]}]: ').strip()
        if text=='!':raise BusinessRuleError('Operation cancelled')
        if not text:continue
        if text=='NULL':
            if col['notnull']:raise ValueError(f'{name} is required')
            changes[name]=None
        elif col['type']=='INTEGER':changes[name]=int(text)
        elif col['type'] in ('NUMERIC','REAL'):
            changes[name]=float(text)
            if not math.isfinite(changes[name]):raise ValueError('Value must be finite')
        else:changes[name]=text
    update(conn,table,key,value,changes)

def confirm_delete(conn,table,key):
    value=read(f'{key} to delete: ',int)
    require(conn,table,key,value)
    if read(f'Delete {table} {value}? Type DELETE: ')!='DELETE':raise BusinessRuleError('Operation cancelled')
    delete_entity(conn,table,key,value)

def subtype_form(conn,did):
    print('Subtype: 0 Generic, 1 S_CAMERA, 2 S_LOCK, 3 THERMOSTAT')
    option=read('Subtype: ',int)
    if option==0:change_subtype(conn,did,None,{});return
    if option==1:table='S_CAMERA';values=dict(Resolution=read('Resolution: '),ViewField=read('ViewField (degrees): ',float))
    elif option==2:table='S_LOCK';values=dict(LockType=read('LockType: '),BatteryLevel=read('BatteryLevel (0-100): ',float))
    elif option==3:table='THERMOSTAT';values=dict(MinTemp=read('MinTemp (C): ',float),MaxTemp=read('MaxTemp (C): ',float))
    else:raise ValueError('Choose 0, 1, 2 or 3')
    change_subtype(conn,did,table,values)

def device_action(conn,choice):
    if choice=='1':
        term=read('Filter DevName or Status [blank=all]: ',optional=True,default='')
        display(conn.execute('SELECT DID,HID,DevName,Status,Category FROM DEVICE WHERE DevName LIKE ? OR Status LIKE ? ORDER BY DID',('%'+term+'%','%'+term+'%')))
    elif choice=='2':
        did=read('DID: ',int);require(conn,'DEVICE','DID',did)
        display(conn.execute('SELECT * FROM DEVICE WHERE DID=?',(did,)))
        for table in SUBTYPES:
            rows=conn.execute(f'SELECT * FROM {table} WHERE DID=?',(did,))
            data=rows.fetchall()
            if data:
                print(table);display(conn.execute(f'SELECT * FROM {table} WHERE DID=?',(did,)))
    elif choice=='3':
        did=insert(conn,'DEVICE',dict(HID=read('HID: ',int),Description=read('Description: '),Status=read('Status [Online/Offline/Maintenance]: '),DevName=read('DevName: '),Category=read('Category [Lighting/Security/Climate/Energy/Sensors]: ')))
        subtype_form(conn,did);print('New DID:',did)
    elif choice=='4':edit_form(conn,'DEVICE','DID')
    elif choice=='5':confirm_delete(conn,'DEVICE','DID')
    elif choice in ('6','8'):
        did=read('DID: ',int);require(conn,'DEVICE','DID',did)
        table='EVENT' if choice=='6' else 'READING'
        display(conn.execute(f'SELECT * FROM {table} WHERE DID=? ORDER BY TimeStamp,2',(did,)))
    elif choice in ('7','9'):
        did=read('DID: ',int);require(conn,'DEVICE','DID',did)
        table,key=('EVENT','EID') if choice=='7' else ('READING','ReadID')
        ident=conn.execute(f'SELECT COALESCE(MAX({key}),0)+1 FROM {table} WHERE DID=?',(did,)).fetchone()[0]
        if table=='EVENT':values=dict(DID=did,EID=ident,TimeStamp=read_timestamp(),Description=read('Description: '))
        else:values=dict(DID=did,ReadID=ident,ReadingType=read('ReadingType: '),Value=read('Value: ',float),TimeStamp=read_timestamp())
        insert(conn,table,values);print(f'New {key}:',ident)
    elif choice=='10':subtype_form(conn,read('DID: ',int))
    else:raise ValueError('Unknown menu option')

def automation_action(conn,choice):
    if choice=='1':list_table(conn,'RULE')
    elif choice=='2':
        rid=read('RID: ',int);require(conn,'RULE','RID',rid)
        display(conn.execute('SELECT * FROM RULE WHERE RID=?',(rid,)))
        print('Actions:');display(conn.execute('SELECT A.* FROM ACTION A JOIN EXECUTES E ON A.AID=E.AID WHERE E.RID=? ORDER BY A.AID',(rid,)))
        print('Triggers:');display(conn.execute('SELECT T.* FROM "TRIGGER" T JOIN IS_ACTIVATED_BY I ON T.TID=I.TID WHERE I.RID=? ORDER BY T.TID',(rid,)))
    elif choice=='3':
        ids=create_rule(conn,read('HID: ',int),read('RName: '),read('Action target DID: ',int),read('ActionType: '),read('Trigger Condition: '),read('Trigger DID [blank=none]: ',int,True))
        print('New RID, AID, TID:',*ids)
    elif choice=='4':edit_form(conn,'RULE','RID')
    elif choice=='5':confirm_delete(conn,'RULE','RID')
    elif choice=='6':
        cid=read('CID: ',int);require(conn,'CUSTOMER','CID',cid)
        display(conn.execute('SELECT R.RID,R.RName,H.HID,C.CID,C.Name FROM RULE R JOIN HUB H ON R.HID=H.HID JOIN CUSTOMER C ON H.CID=C.CID WHERE C.CID=? ORDER BY R.RID',(cid,)))
    elif choice in ('7','11'):list_table(conn,'ACTION' if choice=='7' else 'TRIGGER')
    elif choice in ('8','12'):
        rid=read('Attach to RID: ',int);require(conn,'RULE','RID',rid)
        if choice=='8':
            aid=insert(conn,'ACTION',dict(DID=read('Target DID: ',int),ActionType=read('ActionType: ')))
            insert(conn,'EXECUTES',dict(RID=rid,AID=aid));print('New AID:',aid)
        else:
            tid=insert(conn,'TRIGGER',dict(DID=read('DID [blank=none]: ',int,True),Condition=read('Condition: ')))
            insert(conn,'IS_ACTIVATED_BY',dict(RID=rid,TID=tid));print('New TID:',tid)
    elif choice in ('9','13'):edit_form(conn,'ACTION' if choice=='9' else 'TRIGGER','AID' if choice=='9' else 'TID')
    elif choice in ('10','14'):confirm_delete(conn,'ACTION' if choice=='10' else 'TRIGGER','AID' if choice=='10' else 'TID')
    elif choice in ('15','16','17','18'):
        is_action=choice in ('15','16');table='EXECUTES' if is_action else 'IS_ACTIVATED_BY';key='AID' if is_action else 'TID'
        rid=read('RID: ',int);value=read(key+': ',int)
        if choice in ('15','17'):insert(conn,table,{'RID':rid,key:value})
        else:
            cur=conn.execute(f'DELETE FROM {table} WHERE RID=? AND {key}=?',(rid,value))
            if not cur.rowcount:raise BusinessRuleError('Association does not exist')
    else:raise ValueError('Unknown menu option')

def customer_action(conn,choice):
    if choice=='1':
        display(conn.execute('SELECT C.*,COUNT(H.HID) AS HubCount,CASE WHEN COUNT(H.HID)>0 THEN \'Active\' ELSE \'Unassigned\' END AS CustomerStatus FROM CUSTOMER C LEFT JOIN HUB H ON C.CID=H.CID GROUP BY C.CID ORDER BY C.CID'))
    elif choice=='2':
        ids=create_customer(conn,read('Name: '),read('Address: '),read('Email: '),read('Initial hub Location: '),read('Initial hub PID: ',int),read_date('Initial hub Date [YYYY-MM-DD]: '))
        print('New CID, HID:',*ids)
    elif choice=='3':edit_form(conn,'CUSTOMER','CID')
    elif choice=='4':confirm_delete(conn,'CUSTOMER','CID')
    elif choice=='5':
        display(conn.execute('SELECT H.HID,H.CID,C.Name,H.Location,H.Date,P.PID,P.PName,P.Cost FROM HUB H JOIN CUSTOMER C ON H.CID=C.CID JOIN PLAN P ON H.PID=P.PID ORDER BY H.HID'))
    elif choice=='6':
        hid=insert(conn,'HUB',dict(CID=read('CID: ',int),PID=read('PID: ',int),Location=read('Location: '),Date=read_date('Date [YYYY-MM-DD]: ')));print('New HID:',hid)
    elif choice=='7':edit_form(conn,'HUB','HID')
    elif choice=='8':confirm_delete(conn,'HUB','HID')
    elif choice=='9':
        hid=read('HID: ',int);pid=read('New PID: ',int);update(conn,'HUB','HID',hid,{'PID':pid})
    elif choice=='10':list_table(conn,'PLAN')
    elif choice=='11':
        pid=insert(conn,'PLAN',dict(PName=read('PName: '),Cost=read('Monthly Cost: ',float)));print('New PID:',pid)
    elif choice=='12':edit_form(conn,'PLAN','PID')
    elif choice=='13':confirm_delete(conn,'PLAN','PID')
    else:raise ValueError('Unknown menu option')

DEVICE_MENU='''1 List/search devices    2 Device details
3 Add device             4 Update device
5 Remove device          6 Show device events
7 Add event              8 Show device readings
9 Add reading           10 Set/change subtype
0 Back'''
AUTOMATION_MENU='''1 List rules             2 Rule details
3 Add rule bundle        4 Update rule
5 Remove rule            6 Rules for customer
7 List actions           8 Add action to rule
9 Update action         10 Remove action
11 List triggers        12 Add trigger to rule
13 Update trigger       14 Remove trigger
15 Link existing action 16 Unlink action
17 Link existing trigger 18 Unlink trigger
0 Back'''
CUSTOMER_MENU='''1 Customers/status       2 Add customer + first hub
3 Update customer        4 Remove customer
5 Hubs/subscriptions     6 Add hub
7 Update hub             8 Remove hub
9 Change hub plan       10 List plans
11 Add plan             12 Update plan
13 Remove unused plan
0 Back'''
READ_ONLY={1:{'1','2','6','8'},2:{'1','2','6','7','11'},3:{'1','5','10'}}

def submenu(conn,number):
    title,menu,handler={1:('Device & Event Management',DEVICE_MENU,device_action),2:('Rule & Automation Management',AUTOMATION_MENU,automation_action),3:('Customer & Subscription Management',CUSTOMER_MENU,customer_action)}[number]
    while True:
        print('\n'+title+'\n'+menu);choice=read('Choose: ')
        if choice=='0':return
        try:
            if choice in READ_ONLY[number]:handler(conn,choice)
            else:
                with transaction(conn):handler(conn,choice)
                print('Saved. All integrity checks passed.')
        except (ValueError,sqlite3.Error) as exc:print('Not saved:',exc)

def menu(conn):
    print('SmartHomeHub - CS 631 Group 2\nEnter ! during a form to cancel.')
    while True:
        print('\nMAIN MENU\n1 Device & Event Management\n2 Rule & Automation Management\n3 Customer & Subscription Management\n4 Reporting\n5 Validate database / table counts\n0 Exit')
        try:
            choice=read('Choose: ')
            if choice=='0':print('Goodbye.');return
            if choice in ('1','2','3'):submenu(conn,int(choice))
            elif choice=='4':
                for n,name in enumerate(REPORT_NAMES,1):print(f'{n} {name}')
                print('0 Back');n=read('Report: ',int)
                if n:print(REPORT_NAMES[n-1] if 1<=n<=7 else 'Unknown report');display(report(conn,n))
            elif choice=='5':
                errors=validate_database(conn);print('Validation: '+('; '.join(errors) if errors else 'PASS'))
                for table in TABLES:print(f'{table}: {conn.execute(f"SELECT COUNT(*) FROM {quote(table)}").fetchone()[0]}')
            else:print('Unknown menu option.')
        except (ValueError,sqlite3.Error) as exc:print('Error:',exc)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,default=BASE/'data/smarthomehub.db')
    parser.add_argument('--init',action='store_true',help='Initialize a new database with demo data')
    parser.add_argument('--reset-demo',action='store_true',help='Explicitly delete chosen DB and restore demo data')
    parser.add_argument('--validate',action='store_true')
    parser.add_argument('--reports',action='store_true',help='Print all seven reports')
    args=parser.parse_args(argv)
    if args.init and args.reset_demo:parser.error('Choose --init OR --reset-demo')
    if args.init or args.reset_demo:
        initialize(args.db,force=args.reset_demo);print('Demo database initialized:',args.db)
        if not args.reports and not args.validate:return 0
    if not args.db.is_file():
        print('Database not found. Run: python3 smarthomehub.py --init',file=sys.stderr);return 1
    conn=connect(args.db)
    try:
        actual={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if actual!=set(TABLES):raise BusinessRuleError('Database schema does not match the 14 D2 relations')
        errors=validate_database(conn)
        if errors:raise BusinessRuleError('; '.join(errors))
        if args.validate:
            print('Validation: PASS (foreign keys, checks, specialization, minimum participation)')
            for table in TABLES:print(table,conn.execute(f'SELECT COUNT(*) FROM {quote(table)}').fetchone()[0])
        if args.reports:
            for n,name in enumerate(REPORT_NAMES,1):print('\nREPORT',n,'-',name);display(report(conn,n))
        if not args.reports and not args.validate:menu(conn)
    finally:conn.close()
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,sqlite3.Error) as exc:print('Error:',exc,file=sys.stderr);sys.exit(1)
    except (EOFError,KeyboardInterrupt):print('\nSession ended; incomplete operations were rolled back.');sys.exit(0)
