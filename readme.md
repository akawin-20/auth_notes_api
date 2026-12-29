# Private Notes

แอปจดโน้ตส่วนตัว สร้างด้วย FastAPI และ SQLite

## ฟีเจอร์
- สมัครสมาชิก / ล็อกอิน / ล็อกเอาต์
- เก็บรหัสผ่านแบบ hash พร้อม salt (PBKDF2)
- เพิ่ม ดู แก้ และลบโน้ตของตัวเอง

## วิธีรัน
ต้องใช้ Python 3.10 ขึ้นไป
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
เปิด http://127.0.0.1:8000

## API
| Method | Path | ต้องล็อกอิน |
|---|---|---|
| POST | /register | ไม่ |
| POST | /login | ไม่ |
| POST | /logout | ใช่ |
| GET | /me | ใช่ |
| GET, POST | /notes | ใช่ |
| GET | /notes/with-author | ใช่ |
| PUT, DELETE | /notes/{note_id} | ใช่ |

API ที่ต้องล็อกอินให้ส่ง header `Authorization: Bearer <token>`


ลิงค์เว็บ https://auth-notes-api.onrender.com
