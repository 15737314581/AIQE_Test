"""用户管理接口测试。"""


def new_user_payload(**overrides) -> dict:
    payload = {
        "username": "newuser",
        "nickname": "新用户",
        "phone": "13900000001",
        "password": "abc12345",
        "role": "tester",
        "status": "active",
    }
    payload.update(overrides)
    return payload


def test_list_users_default(client, auth_headers):
    """8. 默认分页：共 7 条种子数据，按创建时间/id 倒序。"""
    response = client.get("/api/v1/users", headers=auth_headers)
    assert response.status_code == 200

    data = response.json()["data"]
    assert data["total"] == 7
    assert data["page"] == 1
    assert data["size"] == 10
    assert len(data["items"]) == 7

    ids = [item["id"] for item in data["items"]]
    assert ids == sorted(ids, reverse=True)
    assert "password_hash" not in data["items"][0]


def test_list_users_filters(client, auth_headers, find_user):
    """9. keyword 命中账号/姓名/手机号，role 与 status 精确过滤。"""
    by_nickname = client.get(
        "/api/v1/users", params={"keyword": "张三"}, headers=auth_headers
    ).json()["data"]
    assert by_nickname["total"] == 1
    assert by_nickname["items"][0]["username"] == "test1"

    by_phone = client.get(
        "/api/v1/users", params={"keyword": "13800000005"}, headers=auth_headers
    ).json()["data"]
    assert by_phone["total"] == 1
    assert by_phone["items"][0]["username"] == "dev1"

    by_role = client.get(
        "/api/v1/users", params={"role": "tester"}, headers=auth_headers
    ).json()["data"]
    assert by_role["total"] == 4

    user = find_user("test")
    client.post(f"/api/v1/users/{user['id']}/toggle-status", headers=auth_headers)
    by_status = client.get(
        "/api/v1/users", params={"status": "disabled"}, headers=auth_headers
    ).json()["data"]
    assert by_status["total"] == 1
    assert by_status["items"][0]["username"] == "test"


def test_list_users_paging_boundary(client, auth_headers):
    """10. page 超出归一到最后一页；size 越界返回 422。"""
    last_page = client.get(
        "/api/v1/users", params={"page": 99, "size": 3}, headers=auth_headers
    )
    assert last_page.status_code == 200
    data = last_page.json()["data"]
    assert data["page"] == 3
    assert data["total"] == 7
    assert len(data["items"]) == 1

    for params in ({"size": 0}, {"size": 101}, {"page": 0}):
        response = client.get("/api/v1/users", params=params, headers=auth_headers)
        assert response.status_code == 422


def test_create_user_success(client, auth_headers, login_user):
    """11. 新增用户成功，返回体不含密码，且新用户可登录。"""
    response = client.post("/api/v1/users", json=new_user_payload(), headers=auth_headers)
    assert response.status_code == 200

    body = response.json()
    assert body["message"] == "用户已创建"
    user = body["data"]
    assert user["username"] == "newuser"
    assert user["nickname"] == "新用户"
    assert "password" not in user
    assert "password_hash" not in user

    assert login_user(username="newuser", password="abc12345").status_code == 200


def test_create_duplicate_username(client, auth_headers):
    """12. 新增重复账号 → 400。"""
    response = client.post(
        "/api/v1/users", json=new_user_payload(username="admin"), headers=auth_headers
    )
    assert response.status_code == 400
    assert response.json()["message"] == "该账号已存在"


def test_create_duplicate_phone(client, auth_headers):
    """13. 新增重复手机号 → 400。"""
    response = client.post(
        "/api/v1/users", json=new_user_payload(phone="13800000001"), headers=auth_headers
    )
    assert response.status_code == 400
    assert response.json()["message"] == "该手机号已被使用"


def test_create_user_invalid_payload(client, auth_headers):
    """14. 非法手机号/短密码/非法角色 → 422。"""
    bad_phone = client.post(
        "/api/v1/users", json=new_user_payload(phone="123"), headers=auth_headers
    )
    assert bad_phone.status_code == 422
    assert "手机号" in bad_phone.json()["message"]

    short_password = client.post(
        "/api/v1/users", json=new_user_payload(password="123"), headers=auth_headers
    )
    assert short_password.status_code == 422
    assert short_password.json()["message"] == "密码长度为 6-20 位"

    bad_role = client.post(
        "/api/v1/users", json=new_user_payload(role="boss"), headers=auth_headers
    )
    assert bad_role.status_code == 422


def test_user_detail(client, auth_headers, find_user):
    """15. 详情：存在返回，不存在 404。"""
    user = find_user("test")
    response = client.get(f"/api/v1/users/{user['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["username"] == "test"

    missing = client.get("/api/v1/users/999999", headers=auth_headers)
    assert missing.status_code == 404
    assert missing.json()["message"] == "用户不存在或已被删除"


def test_update_user(client, auth_headers, find_user):
    """16. 编辑成功；与他人的账号/手机号冲突 → 400；不存在 → 404。"""
    user = find_user("test")

    updated = client.put(
        f"/api/v1/users/{user['id']}",
        json={
            "username": "test",
            "nickname": "测试组-李雷",
            "phone": user["phone"],
            "role": "dev",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["nickname"] == "测试组-李雷"
    assert updated.json()["data"]["role"] == "dev"

    duplicate_username = client.put(
        f"/api/v1/users/{user['id']}",
        json={
            "username": "admin",
            "nickname": "测试组-李雷",
            "phone": user["phone"],
            "role": "dev",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert duplicate_username.status_code == 400
    assert duplicate_username.json()["message"] == "该账号已存在"

    duplicate_phone = client.put(
        f"/api/v1/users/{user['id']}",
        json={
            "username": "test",
            "nickname": "测试组-李雷",
            "phone": "13800000001",
            "role": "dev",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert duplicate_phone.status_code == 400
    assert duplicate_phone.json()["message"] == "该手机号已被使用"

    missing = client.put(
        "/api/v1/users/999999",
        json={
            "username": "ghost",
            "nickname": "不存在",
            "phone": "13900000009",
            "role": "guest",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_delete_user(client, auth_headers):
    """17. 删除成功后再查 404。"""
    created = client.post(
        "/api/v1/users",
        json=new_user_payload(username="todelete", phone="13900000002"),
        headers=auth_headers,
    )
    user_id = created.json()["data"]["id"]

    deleted = client.delete(f"/api/v1/users/{user_id}", headers=auth_headers)
    assert deleted.status_code == 200
    assert deleted.json()["message"] == "用户已删除"

    assert client.get(f"/api/v1/users/{user_id}", headers=auth_headers).status_code == 404
    assert client.delete(f"/api/v1/users/{user_id}", headers=auth_headers).status_code == 404


def test_toggle_status(client, auth_headers, login_user):
    """18. 启用/禁用切换，禁用后无法登录。"""
    created = client.post(
        "/api/v1/users",
        json=new_user_payload(username="toggle", phone="13900000003"),
        headers=auth_headers,
    )
    user_id = created.json()["data"]["id"]

    disabled = client.post(f"/api/v1/users/{user_id}/toggle-status", headers=auth_headers)
    assert disabled.json()["data"]["status"] == "disabled"
    assert login_user(username="toggle", password="abc12345").status_code == 403

    enabled = client.post(f"/api/v1/users/{user_id}/toggle-status", headers=auth_headers)
    assert enabled.json()["data"]["status"] == "active"
    assert login_user(username="toggle", password="abc12345").status_code == 200


def test_toggle_missing_user(client, auth_headers):
    """启停不存在的用户 → 404。"""
    response = client.post("/api/v1/users/999999/toggle-status", headers=auth_headers)
    assert response.status_code == 404


def test_users_require_token(client):
    """20. 未携带 token 访问用户接口 → 401。"""
    for method, url in (
        ("get", "/api/v1/users"),
        ("post", "/api/v1/users"),
        ("get", "/api/v1/users/1"),
    ):
        response = getattr(client, method)(url)
        assert response.status_code == 401
