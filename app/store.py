"""Persistence: model versions (with the ops and reason behind each) and markups. Postgres on Render, SQLite locally."""
import json, os, sqlite3, threading, uuid, datetime
DB_URL = os.environ.get('DATABASE_URL')
_lock = threading.Lock()

def _conn():
    if DB_URL:
        import psycopg
        return psycopg.connect(DB_URL, autocommit=True)
    c = sqlite3.connect(os.environ.get('SQLITE_PATH', 'vrp.db'), check_same_thread=False); c.isolation_level = None
    return c

def _q(sql): return sql if DB_URL else sql.replace('%s', '?')

def _x(sql, args=(), fetch=None):
    with _lock:
        c = _conn()
        try:
            cur = c.cursor(); cur.execute(_q(sql), args)
            if fetch == 'one': return cur.fetchone()
            if fetch == 'all': return cur.fetchall()
        finally:
            c.close()

def init(seed_model):
    _x('''create table if not exists versions (id integer primary key, created_at text, parent_id integer, author text,
          reason text, ops text, model text, plan_check text)''' if not DB_URL else
       '''create table if not exists versions (id serial primary key, created_at text, parent_id integer, author text,
          reason text, ops text, model text, plan_check text)''')
    _x('''create table if not exists markups (id text primary key, created_at text, floor text, region text, text text,
          author text, status text, proposal text, log text, version_id integer)''')
    if not _x('select count(*) from versions', fetch='one')[0]:
        add_version(seed_model, None, 'system', 'Seed: built from the stamped city plans and the architect CAD files', [], None)

def now(): return datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z'

def add_version(model, parent_id, author, reason, ops, plan_check):
    _x('insert into versions (created_at, parent_id, author, reason, ops, model, plan_check) values (%s,%s,%s,%s,%s,%s,%s)',
       (now(), parent_id, author, reason, json.dumps(ops), json.dumps(model), json.dumps(plan_check)))
    return latest()['id']

def latest():
    r = _x('select id, created_at, parent_id, author, reason, ops, model, plan_check from versions order by id desc limit 1', fetch='one')
    return _vrow(r)

def get_version(vid):
    return _vrow(_x('select id, created_at, parent_id, author, reason, ops, model, plan_check from versions where id=%s', (vid,), fetch='one'))

def _vrow(r):
    if not r: return None
    return {'id': r[0], 'created_at': r[1], 'parent_id': r[2], 'author': r[3], 'reason': r[4], 'ops': json.loads(r[5] or '[]'),
            'model': json.loads(r[6]), 'plan_check': json.loads(r[7]) if r[7] else None}

def history():
    rows = _x('select id, created_at, parent_id, author, reason, ops from versions order by id desc limit 100', fetch='all')
    return [{'id': r[0], 'created_at': r[1], 'parent_id': r[2], 'author': r[3], 'reason': r[4], 'ops': json.loads(r[5] or '[]')} for r in rows]

def create_markup(floor, region, text, author):
    mid = uuid.uuid4().hex
    _x('insert into markups (id, created_at, floor, region, text, author, status, proposal, log) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)',
       (mid, now(), floor, json.dumps(region), text, author, 'queued', None, json.dumps([])))
    return mid

def get_markup(mid):
    r = _x('select id, created_at, floor, region, text, author, status, proposal, log, version_id from markups where id=%s', (mid,), fetch='one')
    if not r: return None
    return {'id': r[0], 'created_at': r[1], 'floor': r[2], 'region': json.loads(r[3]), 'text': r[4], 'author': r[5], 'status': r[6],
            'proposal': json.loads(r[7]) if r[7] else None, 'log': json.loads(r[8] or '[]'), 'version_id': r[9]}

def list_markups():
    rows = _x('select id from markups order by created_at desc limit 50', fetch='all')
    return [get_markup(r[0]) for r in rows]

def update_markup(mid, **kw):
    for k, v in kw.items():
        if k in ('proposal', 'log'): v = json.dumps(v)
        _x(f'update markups set {k}=%s where id=%s', (v, mid))

def append_log(mid, line):
    m = get_markup(mid); log = (m['log'] if m else []) + [f'{now()[11:19]} {line}']
    update_markup(mid, log=log[-200:])
