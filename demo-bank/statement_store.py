"""SQLite-backed statements, shared by workers and isolated by browser session."""
import base64
import json
from collections.abc import MutableMapping
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import time

from flask import has_request_context, session


def workspace_id():
    import secrets
    if not session.get('workspace_id'):
        session['workspace_id'] = secrets.token_hex(24)
    return session['workspace_id']


class StatementStore(MutableMapping):
    def __init__(self,path,limit=500):
        self.path=str(path)
        self.limit=limit
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.connection() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE IF NOT EXISTS statements (id TEXT PRIMARY KEY, owner TEXT NOT NULL, document TEXT NOT NULL, pdf BLOB, history TEXT NOT NULL, revision INTEGER NOT NULL, created REAL NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS statements_owner ON statements(owner,created)')

    @contextmanager
    def connection(self):
        db=sqlite3.connect(self.path,timeout=30)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def _owner(self):
        return workspace_id() if has_request_context() else None

    def __getitem__(self,key):
        if not isinstance(key,str):raise KeyError(key)
        owner=self._owner()
        with self.connection() as db:
            row=db.execute('SELECT owner,document,pdf,history FROM statements WHERE id=?',(key,)).fetchone()
        if not row or (owner and row[0]!=owner):raise KeyError(key)
        result=json.loads(row[1])
        if row[2] is not None:result['_pdf']=row[2]
        if row[3]:result['_editor_history']=[base64.b64decode(value) for value in json.loads(row[3])]
        return result

    def _encode(self,value):
        document={k:v for k,v in value.items() if k not in {'_pdf','_editor_history'}}
        history=json.dumps([base64.b64encode(v).decode('ascii') for v in value.get('_editor_history',[])])
        return json.dumps(document,ensure_ascii=False),value.get('_pdf'),history,value.get('_editor_revision',0)

    def __setitem__(self,key,value):
        owner=value.get('_owner') or self._owner() or 'local'
        value['_owner']=owner
        document,pdf,history,revision=self._encode(value)
        with self.connection() as db:
            db.execute('INSERT INTO statements VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET document=excluded.document,pdf=excluded.pdf,history=excluded.history,revision=excluded.revision',
                       (key,owner,document,pdf,history,revision,time.time()))
            # Bound each session independently; one visitor cannot evict another's work.
            db.execute('DELETE FROM statements WHERE owner=? AND id NOT IN (SELECT id FROM statements WHERE owner=? ORDER BY created DESC LIMIT ?)',(owner,owner,self.limit))

    def save_if_revision(self,key,value,expected):
        document,pdf,history,revision=self._encode(value)
        with self.connection() as db:
            result=db.execute('UPDATE statements SET document=?,pdf=?,history=?,revision=? WHERE id=? AND owner=? AND revision=?',
                              (document,pdf,history,revision,key,value['_owner'],expected))
            return result.rowcount==1

    def __delitem__(self,key):
        value=self[key]
        with self.connection() as db:db.execute('DELETE FROM statements WHERE id=? AND owner=?',(key,value['_owner']))

    def __iter__(self):
        owner=self._owner()
        with self.connection() as db:
            rows=db.execute('SELECT id FROM statements'+(' WHERE owner=?' if owner else ''),(owner,) if owner else ()).fetchall()
        return iter(row[0] for row in rows)

    def __len__(self):
        return sum(1 for _ in self)
