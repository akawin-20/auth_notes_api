import os
from fastapi.testclient import TestClient
import main

# ลำดับ 3 ขั้นนี้สำคัญ: เปลี่ยน path -> ลบไฟล์เก่า -> สร้างตาราง
main.DB_PATH = "test_notes.db"
if os.path.exists(main.DB_PATH):
    os.remove(main.DB_PATH)
main.init_db()

client = TestClient(main.app)

def test_home():
    assert client.get("/").status_code == 200

def test_unauthorized_notes():
    assert client.get("/notes").status_code == 401

def test_register_login_and_create_note():
    user = {"username": "tester", "password": "1234"}
    assert client.post("/register", json=user).status_code == 201

    res = client.post("/login", json=user)
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.json()['token']}"}

    note = {"title": "Hello", "content": "World"}
    assert client.post("/notes", json=note, headers=headers).status_code == 201

    res = client.get("/notes", headers=headers)
    assert res.status_code == 200
    assert len(res.json()) == 1