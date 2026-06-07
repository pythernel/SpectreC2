"""
SpectreC2 — SQLite persistence layer
"""
import sqlite3
import json
import os
from datetime import datetime, timezone


class C2Database:
    def __init__(self, path: str = "c2_data.db"):
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS beacons (
                id TEXT PRIMARY KEY,
                hostname TEXT DEFAULT 'unknown',
                username TEXT DEFAULT 'unknown',
                os_info TEXT DEFAULT 'unknown',
                internal_ip TEXT DEFAULT '0.0.0.0',
                external_ip TEXT DEFAULT '0.0.0.0',
                pid INTEGER DEFAULT 0,
                arch TEXT DEFAULT 'x64',
                integrity TEXT DEFAULT 'user',
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                active INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                beacon_id TEXT NOT NULL,
                command TEXT NOT NULL,
                args TEXT DEFAULT '',
                status TEXT DEFAULT 'pending',
                result TEXT DEFAULT '',
                error TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                completed_at TEXT,
                FOREIGN KEY(beacon_id) REFERENCES beacons(id)
            );
            CREATE TABLE IF NOT EXISTS listeners (
                name TEXT PRIMARY KEY,
                bind_host TEXT NOT NULL,
                bind_port INTEGER NOT NULL,
                protocol TEXT DEFAULT 'http',
                key_b64 TEXT NOT NULL,
                created_at TEXT NOT NULL,
                active INTEGER DEFAULT 1
            );
        """)
        self.conn.commit()

    def register_beacon(self, beacon_id: str, **kwargs):
        now = datetime.now(timezone.utc).isoformat()
        data = {
            "id": beacon_id,
            "hostname": kwargs.get("hostname", "unknown"),
            "username": kwargs.get("username", "unknown"),
            "os_info": kwargs.get("os", "unknown"),
            "internal_ip": kwargs.get("internal_ip", "0.0.0.0"),
            "external_ip": kwargs.get("external_ip", "0.0.0.0"),
            "pid": kwargs.get("pid", 0),
            "arch": kwargs.get("arch", "x64"),
            "integrity": kwargs.get("integrity", "user"),
            "first_seen": now,
            "last_seen": now,
        }
        try:
            self.conn.execute("""
                INSERT INTO beacons (id, hostname, username, os_info, internal_ip,
                    external_ip, pid, arch, integrity, first_seen, last_seen)
                VALUES (:id, :hostname, :username, :os_info, :internal_ip,
                    :external_ip, :pid, :arch, :integrity, :first_seen, :last_seen)
            """, data)
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            self.heartbeat(beacon_id)
            return False

    def heartbeat(self, beacon_id: str):
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "UPDATE beacons SET last_seen = ?, active = 1 WHERE id = ?",
            (now, beacon_id)
        )
        self.conn.commit()

    def get_active_beacons(self):
        cur = self.conn.execute(
            "SELECT * FROM beacons WHERE active = 1 ORDER BY last_seen DESC"
        )
        return [dict(r) for r in cur.fetchall()]

    def get_beacon(self, beacon_id: str):
        cur = self.conn.execute("SELECT * FROM beacons WHERE id = ?", (beacon_id,))
        r = cur.fetchone()
        return dict(r) if r else None

    def create_task(self, task_id: str, beacon_id: str, command: str, args: str = ""):
        now = datetime.now(timezone.utc).isoformat()
        try:
            self.conn.execute("""
                INSERT INTO tasks (id, beacon_id, command, args, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (task_id, beacon_id, command, args, now))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def get_pending_tasks(self, beacon_id: str):
        cur = self.conn.execute("""
            SELECT * FROM tasks
            WHERE beacon_id = ? AND status = 'pending'
            ORDER BY created_at ASC LIMIT 10
        """, (beacon_id,))
        return [dict(r) for r in cur.fetchall()]

    def complete_task(self, task_id: str, result: str, error: str = ""):
        now = datetime.now(timezone.utc).isoformat()
        status = "failed" if error else "completed"
        self.conn.execute("""
            UPDATE tasks SET status = ?, result = ?, error = ?, completed_at = ?
            WHERE id = ?
        """, (status, result, error, now, task_id))
        self.conn.commit()

    def get_task(self, task_id: str):
        cur = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        r = cur.fetchone()
        return dict(r) if r else None

    def get_beacon_tasks(self, beacon_id: str, limit: int = 50):
        cur = self.conn.execute("""
            SELECT * FROM tasks WHERE beacon_id = ?
            ORDER BY created_at DESC LIMIT ?
        """, (beacon_id, limit))
        return [dict(r) for r in cur.fetchall()]

    def add_listener(self, name: str, bind_host: str, bind_port: int,
                     protocol: str, key_b64: str):
        now = datetime.now(timezone.utc).isoformat()
        try:
            self.conn.execute("""
                INSERT INTO listeners (name, bind_host, bind_port, protocol, key_b64, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name, bind_host, bind_port, protocol, key_b64, now))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def get_listeners(self):
        cur = self.conn.execute(
            "SELECT * FROM listeners WHERE active = 1 ORDER BY created_at DESC"
        )
        return [dict(r) for r in cur.fetchall()]

    def close(self):
        self.conn.close()
