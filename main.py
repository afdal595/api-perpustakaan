from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(title="API Perpustakaan")

# Koneksi ke database
def get_db():
    conn = psycopg2.connect(
        host="localhost",
        database="db_perpustakaan",
        user="postgres",
        password="",
        port=5432
    )
    return conn

# Model data untuk request/response
class BukuCreate(BaseModel):
    judul: str
    pengarang: str
    tahun: Optional[int] = None
    stok: Optional[int] = 1

# GET /buku - Lihat semua buku
@app.get("/buku")
def get_all_buku():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM buku ORDER BY id_buku")
    buku = cur.fetchall()
    cur.close()
    conn.close()
    return {"data": buku}

# GET /buku/{id} - Lihat satu buku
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

# POST /buku - Tambah buku baru
@app.post("/buku")
def create_buku(buku: BukuCreate):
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

# PUT /buku/{id} - Edit buku
@app.put("/buku/{id_buku}")
def update_buku(id_buku: int, buku: BukuCreate):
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

# DELETE /buku/{id} - Hapus buku
@app.delete("/buku/{id_buku}")
def delete_buku(id_buku: int):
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
    return {"message": "API Perpustakaan", "endpoints": ["/buku", "/buku/{id}", "/docs"]}
