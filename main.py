import hashlib
import secrets
import sqlite3

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI()

DB_PATH = "notes.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    );
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    );
    """)
    conn.commit()
    conn.close()


init_db()


class UserAuth(BaseModel):
    username: str
    password: str


class NoteIn(BaseModel):
    title: str
    content: str


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored_hash: str) -> bool:
    salt_hex, digest_hex = stored_hash.split(":")
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return secrets.compare_digest(digest.hex(), digest_hex)


def create_token() -> str:
    return secrets.token_hex(32)


def get_token(authorization: str | None = Header(default=None)) -> str:
    if not authorization:
        raise HTTPException(401, "Not authenticated")
    return authorization.removeprefix("Bearer ")


def get_current_user_id(token: str = Depends(get_token)) -> int:
    conn = get_db()
    row = conn.execute("SELECT user_id FROM sessions WHERE token = ?", (token,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(401, "Invalid token")
    return row["user_id"]


def check_note(note: NoteIn):
    if not note.title.strip() or not note.content.strip():
        raise HTTPException(400, "Title and content are required.")


@app.get("/")
def get_web():
    return FileResponse("index.html")


@app.post("/register", status_code=201)
def register(user: UserAuth):
    if len(user.username) < 3:
        raise HTTPException(400, "Username is too short.")
    if len(user.password) < 4:
        raise HTTPException(400, "Password is too short.")
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (user.username, hash_password(user.password)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Username already exists.")
    finally:
        conn.close()
    return {"message": "Registered"}


@app.post("/login")
def login(user: UserAuth):
    conn = get_db()
    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE username = ?", (user.username,)
    ).fetchone()
    if not row or not verify_password(user.password, row["password_hash"]):
        conn.close()
        raise HTTPException(401, "Invalid username or password")
    token = create_token()
    conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, row["id"]))
    conn.commit()
    conn.close()
    return {"token": token, "username": user.username}


@app.post("/logout")
def logout(token: str = Depends(get_token)):
    conn = get_db()
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()
    conn.close()
    return {"message": "Logged out"}


@app.get("/me")
def me(user_id: int = Depends(get_current_user_id)):
    conn = get_db()
    row = conn.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(401, "User not found")
    return dict(row)


@app.get("/notes")
def get_notes(user_id: int = Depends(get_current_user_id)):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM notes WHERE user_id = ? ORDER BY id DESC", (user_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.get("/notes/with-author")
def get_notes_with_author(user_id: int = Depends(get_current_user_id)):
    conn = get_db()
    rows = conn.execute(
        """
        SELECT notes.id, notes.title, notes.content, notes.created_at,
               users.username AS author
        FROM notes
        JOIN users ON notes.user_id = users.id
        WHERE notes.user_id = ?
        ORDER BY notes.id DESC
        """,
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.post("/notes", status_code=201)
def create_note(note: NoteIn, user_id: int = Depends(get_current_user_id)):
    check_note(note)
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO notes (user_id, title, content) VALUES (?, ?, ?)",
        (user_id, note.title, note.content),
    )
    conn.commit()
    conn.close()
    return {"id": cur.lastrowid, "title": note.title, "content": note.content}


@app.put("/notes/{note_id}")
def update_note(note_id: int, note: NoteIn, user_id: int = Depends(get_current_user_id)):
    check_note(note)
    conn = get_db()
    cur = conn.execute(
        "UPDATE notes SET title = ?, content = ? WHERE id = ? AND user_id = ?",
        (note.title, note.content, note_id, user_id),
    )
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "Note not found")
    return {"id": note_id, "title": note.title, "content": note.content}


@app.delete("/notes/{note_id}")
def delete_note(note_id: int, user_id: int = Depends(get_current_user_id)):
    conn = get_db()
    cur = conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        raise HTTPException(404, "Note not found")
    return {"message": "Deleted"}