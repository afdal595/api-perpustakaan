from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(title="API Perpustakaan")

# Konfigurasi JWT
SECRET_KEY = "rahasia12345gantidenganrandomstring"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Konfigurasi password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Security
security = HTTPBearer()

# Koneksi ke database
def get_db():
    conn = psycopg2.connect(
        host="localhost",
        database="db_perpustakaan",
        user="postgres",
        password="postgres",
        port=5432
    )
    return conn

# Model data untuk buku
class BukuCreate(BaseModel):
    judul: str
    pengarang: str
    tahun: Optional[int] = None
    stok: Optional[int] = 1

# Model data untuk user
class UserCreate(BaseModel):
    username: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

# Helper functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_user(username: str):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cur.fetchone()
    cur.close()
    conn.close()
    return user

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = get_user(username)
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

# REGISTER - Daftar user baru
@app.post("/register")
def register(user: UserCreate):
    print("=== REGISTER DIPANGGIL ===")
    print("Username:", user.username)
    print("Password:", user.password)
    existing_user = get_user(user.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Username sudah terdaftar")
    
    hashed_password = get_password_hash(user.password)
    
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING id_user",
        (user.username, hashed_password)
    )
    conn.commit()
    cur.close()
    conn.close()
    
    return {"message": "User berhasil didaftarkan"}

# LOGIN - Login mendapat token
@app.post("/login", response_model=Token)
def login(user: UserLogin):
    db_user = get_user(user.username)
    if not db_user:
        raise HTTPException(status_code=401, detail="Username atau password salah")
    
    if not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=401, detail="Username atau password salah")
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

# GET /buku - Lihat semua buku (tanpa login)
@app.get("/buku")
def get_all_buku():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM buku ORDER BY id_buku")
    buku = cur.fetchall()
    cur.close()
    conn.close()
    return {"data": buku}

# GET /buku/{id} - Lihat satu buku (tanpa login)
@app.get("/buku/{id_buku}")
def get_buku_by_id(id_buku: int):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM buku WHERE id_buku = %s", (id_buku,))
    buku = cur.fetchone()
    cur.close()
    conn.close()
    if not buku:
        raise HTTPException(status_code=404, detail="Buku tidak ditemukan")
    return {"data": buku}

# POST /buku - Tambah buku baru (WAJIB LOGIN)
@app.post("/buku")
def create_buku(buku: BukuCreate, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO buku (judul, pengarang, tahun, stok) VALUES (%s, %s, %s, %s) RETURNING id_buku",
        (buku.judul, buku.pengarang, buku.tahun, buku.stok)
    )
    id_baru = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "Buku berhasil ditambahkan", "id_buku": id_baru}

# PUT /buku/{id} - Edit buku (WAJIB LOGIN)
@app.put("/buku/{id_buku}")
def update_buku(id_buku: int, buku: BukuCreate, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "UPDATE buku SET judul = %s, pengarang = %s, tahun = %s, stok = %s WHERE id_buku = %s",
        (buku.judul, buku.pengarang, buku.tahun, buku.stok, id_buku)
    )
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Buku tidak ditemukan")
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "Buku berhasil diupdate"}

# DELETE /buku/{id} - Hapus buku (WAJIB LOGIN)
@app.delete("/buku/{id_buku}")
def delete_buku(id_buku: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM buku WHERE id_buku = %s", (id_buku,))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Buku tidak ditemukan")
    conn.commit()
    cur.close()
    conn.close()
    return {"message": "Buku berhasil dihapus"}

# Root endpoint
@app.get("/")
def root():
    return {"message": "API Perpustakaan", "endpoints": ["/buku", "/buku/{id}", "/register", "/login", "/docs"]}
