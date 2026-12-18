"""历史草稿：SQLite 本地保存，所有生成结果自动入库。"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from config import DATA_DIR

DB_PATH = DATA_DIR / "drafts.db"


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute(
        """CREATE TABLE IF NOT EXISTS drafts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created TEXT, feature TEXT, title TEXT, inputs TEXT, output TEXT)"""
    )
    return c


def save_draft(feature: str, title: str, inputs: dict, output: str) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO drafts(created, feature, title, inputs, output) VALUES(?,?,?,?,?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), feature, title or "(无标题)", json.dumps(inputs, ensure_ascii=False, default=str), output),
        )
        return cur.lastrowid


def list_drafts(feature: str | None = None, keyword: str = "", limit: int = 200) -> list[dict]:
    sql = "SELECT id, created, feature, title FROM drafts WHERE 1=1"
    args: list = []
    if feature:
        sql += " AND feature=?"
        args.append(feature)
    if keyword:
        sql += " AND (title LIKE ? OR output LIKE ?)"
        args += [f"%{keyword}%", f"%{keyword}%"]
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    with _conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def get_draft(draft_id: int) -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone()
    if not r:
        return None
    d = dict(r)
    try:
        d["inputs"] = json.loads(d["inputs"])
    except Exception:
        pass
    return d


def latest(feature: str, title: str | None = None) -> dict | None:
    sql, args = "SELECT id FROM drafts WHERE feature=?", [feature]
    if title:
        sql += " AND title=?"
        args.append(title)
    sql += " ORDER BY id DESC LIMIT 1"
    with _conn() as c:
        r = c.execute(sql, args).fetchone()
    return get_draft(r["id"]) if r else None


def delete_draft(draft_id: int) -> None:
    with _conn() as c:
        c.execute("DELETE FROM drafts WHERE id=?", (draft_id,))
