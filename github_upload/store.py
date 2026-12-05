"""기관 문의·회신 저장 (SQLite)."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "data" / "inquiries.db"
USAGE_CHOICES = ["사용 경험 있음", "확인 어려움"]


def _conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS inquiry(
        id INTEGER PRIMARY KEY, created TEXT, model_id TEXT, model_name TEXT,
        target TEXT, dlvr_req_no TEXT, asker TEXT, question TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS answer(
        id INTEGER PRIMARY KEY, inquiry_id INTEGER, created TEXT, responder TEXT,
        usage TEXT, body TEXT, is_demo INTEGER DEFAULT 0)""")
    return c


def add_inquiry(model_id, model_name, target, dlvr_req_no, asker, question) -> int:
    with _conn() as c:
        cur = c.execute("INSERT INTO inquiry(created, model_id, model_name, target, dlvr_req_no, asker, question)"
                        " VALUES(?,?,?,?,?,?,?)",
                        (datetime.now().isoformat(timespec="minutes"), model_id, model_name,
                         target, dlvr_req_no, asker, question))
        return cur.lastrowid


def add_answer(inquiry_id: int, responder: str, usage: str, body: str, is_demo: bool = False):
    with _conn() as c:
        c.execute("INSERT INTO answer(inquiry_id, created, responder, usage, body, is_demo) VALUES(?,?,?,?,?,?)",
                  (inquiry_id, datetime.now().isoformat(timespec="minutes"), responder, usage, body, int(is_demo)))


def inquiries(model_id: str | None = None) -> pd.DataFrame:
    with _conn() as c:
        q = """SELECT i.id AS 문의번호, i.created AS 문의일시, i.target AS 문의기관, i.question AS 질문,
                      a.responder AS 회신자, a.usage AS 사용여부, a.body AS 회신내용,
                      CASE WHEN a.id IS NULL THEN '미회신' WHEN a.is_demo=1 THEN '회신(시연용)' ELSE '회신' END AS 상태,
                      i.dlvr_req_no AS 근거납품요구번호
               FROM inquiry i LEFT JOIN answer a ON a.inquiry_id = i.id"""
        args = ()
        if model_id:
            q += " WHERE i.model_id = ?"
            args = (model_id,)
        return pd.read_sql_query(q + " ORDER BY i.id DESC", c, params=args)
