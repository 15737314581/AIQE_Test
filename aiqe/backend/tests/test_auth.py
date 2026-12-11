"""登录功能接口测试。"""

import re


def test_login_success(client, login_user):
    """1. 登录成功返回 token 与用户信息，且不含密码。"""
    response = login_user()
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["token"]
    assert data["tokenType"] == "Bearer"
    assert data["expiresIn"] == 480 * 60

    user = data["user"]
    assert user["username"] == "admin"
    assert user["role"] == "admin"
    assert user["status"] == "active"
    assert "password" not in user
    assert "password_hash" not in user
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", user["created_at"])


def test_login_wrong_password(client, login_user):
    """2. 密码错误 → 401。"""
    response = login_user(password="wrong-password")
    assert response.status_code == 401
    assert response.json() == {"code": 401, "message": "账号或密码错误", "data": None}


def test_login_unknown_username(client, login_user):
    """3. 账号不存在 → 401。"""
    response = login_user(username="not-exist")
    assert response.status_code == 401
    assert response.json()["message"] == "账号或密码错误"


def test_login_disabled_user(client, login_user, auth_headers):
    """4. 账号被禁用 → 403。"""
    target = client.get(
        "/api/v1/users", params={"keyword": "test"}, headers=auth_headers
    ).json()["data"]["items"]
    user = next(item for item in target if item["username"] == "test")

    toggled = client.post(f"/api/v1/users/{user['id']}/toggle-status", headers=auth_headers)
    assert toggled.status_code == 200
    assert toggled.json()["data"]["status"] == "disabled"

    response = login_user(username="test")
    assert response.status_code == 403
    assert response.json()["message"] == "该账号已被禁用，请联系管理员"


def test_login_invalid_payload(client):
    """5. 缺少字段或空密码 → 422。"""
    missing = client.post("/api/v1/auth/login", json={"username": "admin"})
    assert missing.status_code == 422
    assert "密码" in missing.json()["message"]

    empty = client.post("/api/v1/auth/login", json={"username": "admin", "password": ""})
    assert empty.status_code == 422
    assert empty.json()["message"] == "请输入密码"


def test_auth_me(client, auth_headers):
    """6. /auth/me 带 token 成功、无 token 与伪造 token 均 401。"""
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["username"] == "admin"

    # 登录会下发 HttpOnly Cookie，模拟匿名访问前先清空客户端 Cookie
    client.cookies.clear()
    anonymous = client.get("/api/v1/auth/me")
    assert anonymous.status_code == 401

    forged = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer fake.token.value"})
    assert forged.status_code == 401
    assert forged.json()["message"] == "登录已失效，请重新登录"


def test_logout(client, auth_headers):
    """退出登录返回成功（无状态实现）。"""
    response = client.post("/api/v1/auth/logout", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["code"] == 0


def test_reset_password_then_login(client, login_user, auth_headers, find_user):
    """7. 重置密码后新密码可登录、旧密码失效。"""
    user = find_user("test")

    reset = client.post(
        f"/api/v1/users/{user['id']}/reset-password",
        json={"password": "abc12345"},
        headers=auth_headers,
    )
    assert reset.status_code == 200

    new_login = login_user(username="test", password="abc12345")
    assert new_login.status_code == 200

    old_login = login_user(username="test", password="123456")
    assert old_login.status_code == 401


def test_reset_password_default(client, login_user, auth_headers, find_user):
    """重置密码不传新密码时重置为 123456。"""
    user = find_user("test")
    client.post(
        f"/api/v1/users/{user['id']}/reset-password",
        json={"password": "abc12345"},
        headers=auth_headers,
    )

    reset = client.post(f"/api/v1/users/{user['id']}/reset-password", headers=auth_headers)
    assert reset.status_code == 200

    assert login_user(username="test", password="123456").status_code == 200
    assert login_user(username="test", password="abc12345").status_code == 401
