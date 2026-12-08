"""Injury backup feed (DECISIONS.md "Injury feed backups", 2026-12-07): ESPN refused our server with 403 from Dec 2, so
fetch() tries ESPN's second host, and the Mac relay's pushed feed is synced under the same rules (empty feed refused)."""
import requests

from backend.nba import injuries


class _Resp:
    def __init__(self, code, body=None):
        self.code, self.body = code, body

    def raise_for_status(self):
        if self.code >= 400:
            raise requests.HTTPError(f"{self.code} Client Error: Forbidden")

    def json(self):
        return self.body


def test_fetch_falls_back_to_espns_second_host(monkeypatch):
    seen = []

    def fake_get(url, **kw):
        seen.append(url)
        return _Resp(403) if "site.api" in url else _Resp(200, {"injuries": []})

    monkeypatch.setattr(injuries.requests, "get", fake_get)
    assert injuries.fetch() == {"injuries": []}
    assert seen == injuries.FEED_URLS and "site.web.api" in seen[1]


class _Cur:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, args=None):
        self.log.append((" ".join(sql.split())[:40], args))

    def fetchone(self):
        return {"id": 7}


class _Conn:
    def __init__(self):
        self.log = []

    def cursor(self):
        return _Cur(self.log)

    def commit(self):
        self.log.append(("commit", None))

    def rollback(self):
        self.log.append(("rollback", None))

    def close(self):
        pass


def test_an_empty_pushed_feed_keeps_the_last_list(monkeypatch):
    conn = _Conn()
    monkeypatch.setattr(injuries, "get_db", lambda: conn)
    out = injuries.sync("mac", {"injuries": []})
    assert out["ok"] is False and "no injuries" in out["error"]
    assert not any(s.startswith("DELETE FROM nba_injuries") for s, _ in conn.log)        # the list is never wiped
    assert conn.log[0][0].startswith("INSERT INTO nba_sync_runs") and conn.log[0][1] == ("mac",)
