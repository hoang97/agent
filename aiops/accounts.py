"""Quản lý tenant, tài khoản và thành viên tenant.

Tenant chỉ lưu trữ, tài khoản chỉ vô hiệu hóa, không xóa: chat, audit, phiếu duyệt và lệnh đã chạy vẫn trỏ tới id của chúng.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets

from . import connections, db
from .incidents.common import BOT
from .tools import ROLE_CHOICES

MEMBER_ROLES = ("viewer", *ROLE_CHOICES)  # viewer: chỉ xem (Tenant.require_writer)
_USERNAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{1,63}")
_TENANT_NAME = re.compile(r"[\w][\w .-]{0,63}")
MIN_PASSWORD = 12


class AccountError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, _ = stored.split("$", 1)
    return secrets.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def _new_password(password: str | None) -> tuple[str, str | None]:
    """Trả về (hash, mật khẩu sinh ra để hiện một lần cho admin; None nếu admin tự đặt)."""
    if password:
        if not MIN_PASSWORD <= len(password) <= 256:
            raise AccountError(f"mật khẩu cần {MIN_PASSWORD}–256 ký tự")
        return hash_password(password), None
    generated = secrets.token_urlsafe(12)
    return hash_password(generated), generated


# ---- tenant ----

def _tenant(conn, tenant_id: str) -> dict:
    r = conn.execute("SELECT id, name, archived_at FROM tenant WHERE id=?", (tenant_id,)).fetchone()
    if r is None:
        raise AccountError("không tìm thấy tenant", 404)
    return dict(r)


def _tenant_name(conn, name: str, tenant_id: str | None = None) -> str:
    name = name.strip()
    if not _TENANT_NAME.fullmatch(name):
        raise AccountError("tên tenant 1–64 ký tự: chữ, số, dấu cách, '.', '-', '_'")
    if conn.execute("SELECT 1 FROM tenant WHERE lower(name)=lower(?) AND id!=?", (name, tenant_id or "")).fetchone():
        raise AccountError(f"đã có tenant tên {name}", 409)
    return name


def list_tenants(conn) -> list[dict]:
    out = []
    for r in conn.execute("SELECT id, name, archived_at FROM tenant ORDER BY archived_at IS NOT NULL, name").fetchall():
        members = conn.execute("SELECT u.username, m.role FROM membership m JOIN app_user u ON u.id=m.user_id "
                               "WHERE m.tenant_id=? AND u.username!=?", (r["id"], BOT)).fetchall()
        out.append({**dict(r), "members": len({m["username"] for m in members}),
                    "admins": sorted({m["username"] for m in members if m["role"] == "tenant_admin"})})
    return out


def create_tenant(conn, name: str) -> dict:
    name = _tenant_name(conn, name)
    org = conn.execute("SELECT id FROM org ORDER BY rowid LIMIT 1").fetchone()
    if org is None:
        raise AccountError("chưa có tổ chức", 409)
    tid = db.new_id()
    with db.tx(conn):
        conn.execute("INSERT INTO tenant(id,org_id,name,policy) VALUES (?,?,?,?)", (tid, org["id"], name, json.dumps({})))
        connections.ensure_builtin(conn)
    return _tenant(conn, tid)


def rename_tenant(conn, tenant_id: str, name: str) -> dict:
    _tenant(conn, tenant_id)
    conn.execute("UPDATE tenant SET name=? WHERE id=?", (_tenant_name(conn, name, tenant_id), tenant_id))
    return _tenant(conn, tenant_id)


def set_archived(conn, tenant_id: str, archived: bool) -> dict:
    _tenant(conn, tenant_id)
    if archived and not conn.execute("SELECT 1 FROM tenant WHERE id!=? AND archived_at IS NULL", (tenant_id,)).fetchone():
        raise AccountError("không lưu trữ được tenant cuối cùng còn hoạt động", 409)
    conn.execute("UPDATE tenant SET archived_at=? WHERE id=?", (db.iso() if archived else None, tenant_id))
    return _tenant(conn, tenant_id)


# ---- tài khoản ----

def _user(conn, user_id: str) -> dict:
    r = conn.execute("SELECT id, username, is_org_admin, disabled_at FROM app_user WHERE id=? AND username!=?", (user_id, BOT)).fetchone()
    if r is None:
        raise AccountError("không tìm thấy tài khoản", 404)
    return {**dict(r), "is_org_admin": bool(r["is_org_admin"])}


def _username(conn, username: str, user_id: str | None = None) -> str:
    username = username.strip()
    if not _USERNAME.fullmatch(username):
        raise AccountError("tên đăng nhập 2–64 ký tự: chữ không dấu, số, '.', '_', '-', '@'")
    if username.lower() == BOT or conn.execute("SELECT 1 FROM app_user WHERE lower(username)=lower(?) AND id!=?", (username, user_id or "")).fetchone():
        raise AccountError(f"đã có tài khoản tên {username}", 409)
    return username


def _active_org_admins(conn, excluding: str) -> int:
    return conn.execute("SELECT count(*) n FROM app_user WHERE is_org_admin=1 AND disabled_at IS NULL AND id!=?", (excluding,)).fetchone()["n"]


def list_users(conn) -> list[dict]:
    out = []
    for r in conn.execute("SELECT id, username, is_org_admin, disabled_at FROM app_user WHERE username!=? "
                          "ORDER BY disabled_at IS NOT NULL, lower(username)", (BOT,)).fetchall():
        tenants: dict[str, dict] = {}
        for m in conn.execute("SELECT t.id, t.name, m.role FROM membership m JOIN tenant t ON t.id=m.tenant_id "
                              "WHERE m.user_id=? AND t.archived_at IS NULL ORDER BY t.name", (r["id"],)).fetchall():
            tenants.setdefault(m["id"], {"id": m["id"], "name": m["name"], "roles": []})["roles"].append(m["role"])
        last = conn.execute("SELECT max(created_at) at FROM session WHERE user_id=?", (r["id"],)).fetchone()["at"]
        out.append({**dict(r), "is_org_admin": bool(r["is_org_admin"]), "tenants": list(tenants.values()), "last_login": last})
    return out


def create_user(conn, username: str, *, is_org_admin: bool = False, password: str | None = None) -> tuple[dict, str | None]:
    username = _username(conn, username)
    pw_hash, generated = _new_password(password)
    uid = db.new_id()
    conn.execute("INSERT INTO app_user(id,username,pw_hash,is_org_admin) VALUES (?,?,?,?)", (uid, username, pw_hash, int(is_org_admin)))
    return _user(conn, uid), generated


def update_user(conn, actor_id: str, user_id: str, *, username: str | None = None, is_org_admin: bool | None = None) -> dict:
    user = _user(conn, user_id)
    with db.tx(conn):
        if username is not None and username.strip() != user["username"]:
            conn.execute("UPDATE app_user SET username=? WHERE id=?", (_username(conn, username, user_id), user_id))
        if is_org_admin is not None and is_org_admin != user["is_org_admin"]:
            if not is_org_admin and user_id == actor_id:
                raise AccountError("không tự bỏ quyền org admin của chính mình")
            conn.execute("UPDATE app_user SET is_org_admin=? WHERE id=?", (int(is_org_admin), user_id))
    return _user(conn, user_id)


def reset_password(conn, user_id: str, password: str | None = None) -> str | None:
    """Đặt mật khẩu mới và đăng xuất mọi phiên của tài khoản."""
    _user(conn, user_id)
    pw_hash, generated = _new_password(password)
    with db.tx(conn):
        conn.execute("UPDATE app_user SET pw_hash=? WHERE id=?", (pw_hash, user_id))
        conn.execute("DELETE FROM session WHERE user_id=?", (user_id,))
    return generated


def set_disabled(conn, actor_id: str, user_id: str, disabled: bool) -> dict:
    """Vô hiệu hóa: khóa đăng nhập, đăng xuất mọi phiên, gỡ khỏi mọi tenant. Bật lại thì org admin thêm lại vào tenant."""
    user = _user(conn, user_id)
    if disabled:
        if user_id == actor_id:
            raise AccountError("không tự vô hiệu hóa tài khoản của chính mình")
        if user["is_org_admin"] and not _active_org_admins(conn, user_id):
            raise AccountError("không vô hiệu hóa được org admin cuối cùng", 409)
        with db.tx(conn):
            conn.execute("UPDATE app_user SET disabled_at=? WHERE id=?", (db.iso(), user_id))
            conn.execute("DELETE FROM session WHERE user_id=?", (user_id,))
            conn.execute("DELETE FROM membership WHERE user_id=?", (user_id,))
    else:
        conn.execute("UPDATE app_user SET disabled_at=NULL WHERE id=?", (user_id,))
    return _user(conn, user_id)


# ---- thành viên tenant ----

def members(conn, tenant_id: str) -> list[dict]:
    by_user: dict[str, dict] = {}
    for r in conn.execute("SELECT u.id, u.username, u.is_org_admin, m.role FROM membership m JOIN app_user u ON u.id=m.user_id "
                          "WHERE m.tenant_id=? AND u.username!=? ORDER BY lower(u.username)", (tenant_id, BOT)).fetchall():
        by_user.setdefault(r["id"], {"id": r["id"], "username": r["username"], "is_org_admin": bool(r["is_org_admin"]), "roles": []})["roles"].append(r["role"])
    for m in by_user.values():
        m["roles"] = [r for r in MEMBER_ROLES if r in m["roles"]] + sorted(set(m["roles"]) - set(MEMBER_ROLES))
    return list(by_user.values())


def candidates(conn, tenant_id: str) -> list[dict]:
    """Tài khoản đang hoạt động chưa thuộc tenant: chỉ tên, để tenant admin chọn khi thêm thành viên."""
    rs = conn.execute("SELECT id, username FROM app_user WHERE disabled_at IS NULL AND username!=? "
                      "AND id NOT IN (SELECT user_id FROM membership WHERE tenant_id=?) ORDER BY lower(username)", (BOT, tenant_id)).fetchall()
    return [dict(r) for r in rs]


def _check_roles(roles: list[str]) -> list[str]:
    if set(roles) - set(MEMBER_ROLES):
        raise AccountError(f"vai trò phải thuộc {list(MEMBER_ROLES)}")
    roles = [r for r in MEMBER_ROLES if r in roles]
    if not roles:
        raise AccountError("cần ít nhất một vai trò")
    if "viewer" in roles and ({"member", "tenant_admin"} & set(roles)):
        raise AccountError("viewer là chỉ xem, không đi cùng member hay tenant_admin")
    return roles


def set_roles(conn, tenant_id: str, actor_id: str, actor_is_org_admin: bool, user_id: str, roles: list[str]) -> list[dict]:
    """Thêm thành viên hoặc thay toàn bộ vai trò của họ trong tenant."""
    roles = _check_roles(roles)
    user = _user(conn, user_id)
    if user["disabled_at"]:
        raise AccountError("tài khoản đã bị vô hiệu hóa")
    if user_id == actor_id and not actor_is_org_admin and "tenant_admin" not in roles:
        raise AccountError("không tự bỏ quyền tenant_admin của chính mình; nhờ tenant admin khác hoặc org admin")
    with db.tx(conn):
        conn.execute("DELETE FROM membership WHERE tenant_id=? AND user_id=?", (tenant_id, user_id))
        conn.executemany("INSERT INTO membership(tenant_id,user_id,role) VALUES (?,?,?)", [(tenant_id, user_id, r) for r in roles])
    return members(conn, tenant_id)


def remove_member(conn, tenant_id: str, actor_id: str, actor_is_org_admin: bool, user_id: str) -> list[dict]:
    _user(conn, user_id)
    if user_id == actor_id and not actor_is_org_admin:
        raise AccountError("không tự rời tenant; nhờ tenant admin khác hoặc org admin")
    if not conn.execute("DELETE FROM membership WHERE tenant_id=? AND user_id=?", (tenant_id, user_id)).rowcount:
        raise AccountError("tài khoản không thuộc tenant này", 404)
    return members(conn, tenant_id)
