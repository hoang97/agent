from conftest import PASSWORD, Session

NEW = "mat-khau-tam-du-dai"


def _login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def _uid(admin, username):
    return next(u["id"] for u in admin.get("/api/admin/users", tenant=False).json() if u["username"] == username)


def test_admin_endpoints_need_org_admin(users):
    alice = users["alice"]
    assert alice.get("/api/admin/users", tenant=False).status_code == 403
    assert alice.post("/api/admin/tenants", tenant=False, json={"name": "x"}).status_code == 403


def test_create_user_generates_password_once_and_hides_bot(client, users):
    admin = users["admin"]
    r = admin.post("/api/admin/users", tenant=False, json={"username": "dave"})
    assert r.status_code == 200, r.text
    generated = r.json()["password"]
    assert generated and _login(client, "dave", generated).status_code == 200
    assert admin.post("/api/admin/users", tenant=False, json={"username": "DAVE"}).status_code == 409
    assert admin.post("/api/admin/users", tenant=False, json={"username": "eve", "password": "ngan"}).status_code == 400
    r = admin.post("/api/admin/users", tenant=False, json={"username": "eve", "password": NEW})
    assert r.json()["password"] is None and _login(client, "eve", NEW).status_code == 200
    names = [u["username"] for u in admin.get("/api/admin/users", tenant=False).json()]
    assert "aiops-alerts" not in names and {"admin", "dave", "eve"} <= set(names)


def test_rename_promote_and_reset_password(client, users):
    admin, alice = users["admin"], users["alice"]
    uid = _uid(admin, "alice")
    r = admin.patch(f"/api/admin/users/{uid}", tenant=False, json={"username": "alice2", "is_org_admin": True})
    assert r.status_code == 200 and r.json()["is_org_admin"] is True
    r = admin.post(f"/api/admin/users/{uid}/password", tenant=False, json={})
    temp = r.json()["password"]
    assert alice.get("/api/me", tenant=False).status_code == 401  # mọi phiên cũ bị đăng xuất
    assert _login(client, "alice2", PASSWORD).status_code == 401
    assert _login(client, "alice2", temp).status_code == 200
    admin_id = _uid(admin, "admin")
    assert admin.patch(f"/api/admin/users/{admin_id}", tenant=False, json={"is_org_admin": False}).status_code == 400


def test_disable_locks_out_and_removes_memberships(client, users):
    admin, bob = users["admin"], users["bob"]
    uid = _uid(admin, "bob")
    assert admin.post(f"/api/admin/users/{uid}/disable", tenant=False).status_code == 200
    assert bob.get("/api/me", tenant=False).status_code == 401
    assert _login(client, "bob", PASSWORD).status_code == 403
    assert all(m["username"] != "bob" for m in admin.get("/api/tenant/members").json()["items"])
    assert admin.post(f"/api/admin/users/{_uid(admin, 'admin')}/disable", tenant=False).status_code == 400
    assert admin.post(f"/api/admin/users/{uid}/enable", tenant=False).status_code == 200
    bob = Session(client, "bob")
    assert bob.tenant is None  # bật lại thì phải thêm lại vào tenant


def test_tenant_create_rename_archive_restore(client, users):
    admin, alice = users["admin"], users["alice"]
    r = admin.post("/api/admin/tenants", tenant=False, json={"name": "team-data"})
    assert r.status_code == 200, r.text
    tid = r.json()["id"]
    assert admin.post("/api/admin/tenants", tenant=False, json={"name": "Team-Data"}).status_code == 409
    assert admin.patch(f"/api/admin/tenants/{tid}", tenant=False, json={"name": "team-dw"}).json()["name"] == "team-dw"
    me = admin.get("/api/me", tenant=False).json()
    assert "team-dw" in [t["name"] for t in me["tenants"]]
    admin.tenant, platform = tid, admin.tenant
    tools = admin.get("/api/tools")
    admin.tenant = platform
    assert tools.status_code == 200 and any(t["tool"].startswith("data.") for t in tools.json())  # có kết nối data dựng sẵn

    assert admin.post(f"/api/admin/tenants/{platform}/archive", tenant=False).status_code == 200
    assert alice.get("/api/episodes").status_code == 403
    assert all(t["id"] != platform for t in alice.get("/api/me", tenant=False).json()["tenants"])
    listed = {t["id"]: t for t in admin.get("/api/admin/tenants", tenant=False).json()}
    assert listed[platform]["archived_at"] and "admin" in listed[platform]["admins"]
    assert admin.post(f"/api/admin/tenants/{platform}/restore", tenant=False).status_code == 200
    assert alice.get("/api/episodes").status_code == 200


def test_cannot_archive_last_active_tenant(users):
    admin = users["admin"]
    tenants = admin.get("/api/admin/tenants", tenant=False).json()
    for t in tenants[:-1]:
        assert admin.post(f"/api/admin/tenants/{t['id']}/archive", tenant=False).status_code == 200
    assert admin.post(f"/api/admin/tenants/{tenants[-1]['id']}/archive", tenant=False).status_code == 409


def test_tenant_admin_manages_members(client, users):
    admin, alice = users["admin"], users["alice"]
    dave = admin.post("/api/admin/users", tenant=False, json={"username": "dave", "password": PASSWORD}).json()
    alice_id = _uid(admin, "alice")
    assert alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": ["member"]}).status_code == 403
    assert alice.get("/api/tenant/members").json()["candidates"] == []

    assert admin.put(f"/api/tenant/members/{alice_id}", json={"roles": ["member", "tenant_admin"]}).status_code == 200
    listing = alice.get("/api/tenant/members").json()
    assert listing["can_manage"] and "dave" in [c["username"] for c in listing["candidates"]]
    r = alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": ["viewer", "approver:prod"]})
    assert r.status_code == 200, r.text
    assert next(m for m in r.json()["items"] if m["username"] == "dave")["roles"] == ["viewer", "approver:prod"]
    assert alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": ["viewer", "member"]}).status_code == 400
    assert alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": ["root"]}).status_code == 400
    assert alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": []}).status_code == 400

    assert alice.put(f"/api/tenant/members/{dave['id']}", json={"roles": ["viewer"]}).status_code == 200
    dave_s = Session(client, "dave")
    assert dave_s.post("/api/runs", json={"task": "liệt kê pod"}).status_code == 403  # viewer chỉ xem

    assert alice.put(f"/api/tenant/members/{alice_id}", json={"roles": ["member"]}).status_code == 400
    assert alice._call("DELETE", f"/api/tenant/members/{alice_id}").status_code == 400
    assert alice._call("DELETE", f"/api/tenant/members/{dave['id']}").status_code == 200
    assert dave_s.get("/api/episodes").status_code == 403
    assert alice._call("DELETE", f"/api/tenant/members/{dave['id']}").status_code == 404


def test_create_user_straight_into_tenant(client, users):
    admin = users["admin"]
    r = admin.post("/api/admin/users", tenant=False, json={"username": "frank", "password": PASSWORD, "tenant_id": admin.tenant, "roles": ["viewer"]})
    assert r.status_code == 200, r.text
    assert Session(client, "frank").tenant == admin.tenant
    bad = admin.post("/api/admin/users", tenant=False, json={"username": "gina", "tenant_id": admin.tenant, "roles": ["root"]})
    assert bad.status_code == 400
    assert "gina" not in [u["username"] for u in admin.get("/api/admin/users", tenant=False).json()]  # vai trò sai thì không tạo tài khoản
