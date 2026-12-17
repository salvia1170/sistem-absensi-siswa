import hashlib
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta

import pandas as pd
import streamlit as st

DB = "absensi_siswa.db"
STATUS = ["Hadir", "Sakit", "Izin", "Alpa", "Terlambat"]
ROLE_PETUGAS = "Petugas"
ROLE_ADMIN = "Admin Sekolah"
ROLE_OWNER = "Pemilik/Kepala"
st.set_page_config(page_title="Sistem Absensi Siswa", layout="wide")

@contextmanager
def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def q(sql, params=()):
    with db() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]

def run(sql, params=()):
    with db() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid, cur.rowcount

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"

def verify_password(password, encoded):
    try:
        _, salt, stored = encoded.split("$", 2)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000)
        return secrets.compare_digest(digest.hex(), stored)
    except (AttributeError, ValueError):
        return False

def init_db():
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS kelas(id_kelas INTEGER PRIMARY KEY AUTOINCREMENT,nama_kelas TEXT NOT NULL UNIQUE,tingkat TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS siswa(nis TEXT PRIMARY KEY,nama_siswa TEXT NOT NULL,jenis_kelamin TEXT NOT NULL,id_kelas INTEGER NOT NULL REFERENCES kelas(id_kelas),status_siswa TEXT NOT NULL DEFAULT 'Aktif' CHECK(status_siswa IN ('Aktif','Nonaktif')));
        CREATE TABLE IF NOT EXISTS absensi(id_absensi INTEGER PRIMARY KEY AUTOINCREMENT,nis TEXT NOT NULL REFERENCES siswa(nis),tanggal TEXT NOT NULL,status TEXT NOT NULL,keterangan TEXT,UNIQUE(nis,tanggal));
        CREATE TABLE IF NOT EXISTS akun(id_akun INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT NOT NULL UNIQUE,nama_lengkap TEXT NOT NULL,peran TEXT NOT NULL CHECK(peran IN ('Petugas','Admin Sekolah','Pemilik/Kepala')),kata_sandi TEXT NOT NULL,wajib_ganti_password INTEGER NOT NULL DEFAULT 0);
        """)
        siswa_columns = {row[1] for row in conn.execute("PRAGMA table_info(siswa)").fetchall()}
        if "status_siswa" not in siswa_columns:
            conn.execute("ALTER TABLE siswa ADD COLUMN status_siswa TEXT NOT NULL DEFAULT 'Aktif'")
        conn.executescript("""
        CREATE TRIGGER IF NOT EXISTS prevent_student_identity_update
        BEFORE UPDATE OF nis,nama_siswa,jenis_kelamin,id_kelas ON siswa
        BEGIN SELECT RAISE(ABORT, 'Identitas siswa dikunci; ubah status aktif/nonaktif saja.'); END;
        CREATE TRIGGER IF NOT EXISTS prevent_student_delete
        BEFORE DELETE ON siswa
        BEGIN SELECT RAISE(ABORT, 'Data siswa tidak dapat dihapus. Ubah status menjadi Nonaktif.'); END;
        CREATE TRIGGER IF NOT EXISTS prevent_attendance_delete
        BEFORE DELETE ON absensi
        BEGIN SELECT RAISE(ABORT, 'Riwayat presensi tidak dapat dihapus.'); END;
        """)
        account_sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='akun'").fetchone()[0]
        account_columns = {row[1] for row in conn.execute("PRAGMA table_info(akun)").fetchall()}
        if "Admin Sekolah" not in account_sql or "wajib_ganti_password" not in account_columns:
            old_accounts = [dict(row) for row in conn.execute("SELECT * FROM akun").fetchall()]
            if "CHECK" in account_sql and "Admin Sekolah" not in account_sql:
                conn.execute("ALTER TABLE akun RENAME TO akun_lama")
                conn.execute("CREATE TABLE akun(id_akun INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT NOT NULL UNIQUE,nama_lengkap TEXT NOT NULL,peran TEXT NOT NULL CHECK(peran IN ('Petugas','Admin Sekolah','Pemilik/Kepala')),kata_sandi TEXT NOT NULL,wajib_ganti_password INTEGER NOT NULL DEFAULT 0)")
            elif "wajib_ganti_password" not in account_columns:
                conn.execute("ALTER TABLE akun ADD COLUMN wajib_ganti_password INTEGER NOT NULL DEFAULT 0")
            role_map = {"Petugas": ROLE_PETUGAS, "Kepala": ROLE_ADMIN, "Owner": ROLE_OWNER}
            defaults = {"petugas": ("petugas", "Petugas Absensi", ROLE_PETUGAS, "petugas"), "kepala": ("admin", "Admin Sekolah", ROLE_ADMIN, "admin"), "owner": ("pemilik", "Pemilik/Kepala", ROLE_OWNER, "pemilik")}
            for account in old_accounts:
                old_username = account["username"]
                if old_username in defaults:
                    username, name, role, initial_password = defaults[old_username]
                    duplicate = conn.execute("SELECT 1 FROM akun WHERE username=? AND id_akun<>?", (username, account["id_akun"])).fetchone()
                    if duplicate:
                        username = old_username
                    password_hash = hash_password(initial_password)
                    must_change = 1
                else:
                    username = old_username
                    name = account["nama_lengkap"]
                    role = role_map.get(account["peran"], account["peran"])
                    password_hash = account["kata_sandi"]
                    must_change = account.get("wajib_ganti_password", 0)
                values = (account["id_akun"], username, name, role, password_hash, must_change)
                if "CHECK" in account_sql and "Admin Sekolah" not in account_sql:
                    conn.execute("INSERT INTO akun(id_akun,username,nama_lengkap,peran,kata_sandi,wajib_ganti_password) VALUES (?,?,?,?,?,?)", values)
                else:
                    conn.execute("UPDATE akun SET username=?,nama_lengkap=?,peran=?,kata_sandi=?,wajib_ganti_password=? WHERE id_akun=?", (username,name,role,password_hash,must_change,account["id_akun"]))
            if "CHECK" in account_sql and "Admin Sekolah" not in account_sql:
                conn.execute("DROP TABLE akun_lama")

        if conn.execute("SELECT COUNT(*) FROM akun").fetchone()[0] == 0:
            users = [("petugas","Petugas Absensi",ROLE_PETUGAS,"petugas"),("admin","Admin Sekolah",ROLE_ADMIN,"admin"),("pemilik","Pemilik/Kepala",ROLE_OWNER,"pemilik")]
            conn.executemany("INSERT INTO akun(username,nama_lengkap,peran,kata_sandi,wajib_ganti_password) VALUES (?,?,?,?,1)",[(u,n,r,hash_password(p)) for u,n,r,p in users])
        if conn.execute("SELECT COUNT(*) FROM kelas").fetchone()[0] == 0:
            conn.executemany("INSERT INTO kelas(nama_kelas,tingkat) VALUES (?,?)",[("X-1","X"),("X-2","X"),("XI-1","XI")])
            ids = {r["nama_kelas"]: r["id_kelas"] for r in conn.execute("SELECT id_kelas,nama_kelas FROM kelas")}
            students = [(f"10{i:02d}",f"Siswa {i:02d}","L" if i%2==0 else "P",ids["X-1" if i<=8 else ("X-2" if i<=16 else "XI-1")]) for i in range(1,25)]
            conn.executemany("INSERT INTO siswa(nis,nama_siswa,jenis_kelamin,id_kelas) VALUES (?,?,?,?)",students)
        if conn.execute("SELECT COUNT(*) FROM absensi").fetchone()[0] == 0:
            nises = [r["nis"] for r in conn.execute("SELECT nis FROM siswa WHERE status_siswa='Aktif' ORDER BY nis")]
            statuses = ["Hadir"] * 13 + ["Terlambat"] * 2 + ["Sakit"] * 2 + ["Izin"] * 2 + ["Alpa"]
            tanggal = date.today() - timedelta(days=180)
            while tanggal < date.today():
                if tanggal.weekday() < 5:
                    for i, nis in enumerate(nises):
                        status = statuses[(tanggal.toordinal() * 3 + i * 7) % len(statuses)]
                        conn.execute(
                            "INSERT OR IGNORE INTO absensi(nis,tanggal,status,keterangan) VALUES (?,?,?,?)",
                            (nis, tanggal.isoformat(), status, "Data dummy dashboard"),
                        )
                tanggal += timedelta(days=1)

def login_page():
    st.title("Masuk Sistem")
    with st.form("login"):
        username=st.text_input("Nama pengguna")
        password=st.text_input("Kata sandi",type="password")
        submit=st.form_submit_button("Masuk",type="primary")
    if submit:
        users=q("SELECT * FROM akun WHERE username=?",(username.strip(),))
        if users and verify_password(password,users[0]["kata_sandi"]):
            u=users[0]
            st.session_state.update(authenticated=True,user_id=u["id_akun"],name=u["nama_lengkap"],role=u["peran"],must_change_password=bool(u.get("wajib_ganti_password",0)))
            st.rerun()
        st.error("Nama pengguna atau kata sandi salah.")
    st.expander("Akun awal").code("Petugas: petugas / petugas\nAdmin Sekolah: admin / admin\nPemilik/Kepala: pemilik / pemilik\nPassword awal wajib diganti setelah login pertama.")

def petugas_dashboard():
    st.title("Dashboard Petugas")
    st.caption("Pemantauan pencatatan kehadiran harian.")
    classes = q("SELECT id_kelas,nama_kelas FROM kelas ORDER BY nama_kelas")
    options = {"Semua Kelas": None, **{r["nama_kelas"]: r["id_kelas"] for r in classes}}
    c1, c2 = st.columns(2)
    class_name = c1.selectbox("Kelas", list(options))
    tanggal = c2.date_input("Tanggal", value=date.today())
    sql = """SELECT s.nis,s.nama_siswa,a.status
             FROM siswa s LEFT JOIN absensi a ON a.nis=s.nis AND a.tanggal=?
             WHERE s.status_siswa='Aktif'"""
    params = [tanggal.isoformat()]
    if options[class_name]:
        sql += " AND s.id_kelas=?"
        params.append(options[class_name])
    students = q(sql + " ORDER BY s.nama_siswa", tuple(params))
    total = len(students)
    recorded = sum(row["status"] is not None for row in students)
    missing = [row for row in students if row["status"] is None]
    present = sum(row["status"] in ("Hadir", "Terlambat") for row in students)
    cols = st.columns(4)
    cols[0].metric("Siswa Aktif", total)
    cols[1].metric("Sudah Dicatat", recorded)
    cols[2].metric("Belum Dicatat", len(missing))
    cols[3].metric("Hadir / Terlambat", f"{present/total:.1%}" if total else "-")
    if missing:
        st.subheader("Siswa Belum Dicatat")
        st.dataframe(pd.DataFrame(missing).drop(columns="status"), hide_index=True)


def admin_dashboard():
    st.title("Dashboard Admin Sekolah")
    st.caption("Pemantauan operasional dan kelengkapan absensi seluruh sekolah.")
    selected_date = st.date_input("Tanggal pemantauan", value=date.today(), key="admin_dashboard_date")
    active = q("SELECT COUNT(*) AS n FROM siswa WHERE status_siswa='Aktif'")[0]["n"]
    inactive = q("SELECT COUNT(*) AS n FROM siswa WHERE status_siswa='Nonaktif'")[0]["n"]
    class_count = q("SELECT COUNT(*) AS n FROM kelas")[0]["n"]
    progress = q("""SELECT k.nama_kelas,
                       COUNT(CASE WHEN s.status_siswa='Aktif' THEN 1 END) AS siswa_aktif,
                       COUNT(CASE WHEN s.status_siswa='Aktif' AND a.id_absensi IS NOT NULL THEN 1 END) AS sudah_dicatat
                    FROM kelas k
                    LEFT JOIN siswa s ON s.id_kelas=k.id_kelas
                    LEFT JOIN absensi a ON a.nis=s.nis AND a.tanggal=?
                    GROUP BY k.id_kelas,k.nama_kelas ORDER BY k.nama_kelas""",
                 (selected_date.isoformat(),))
    missing_today = sum(row["siswa_aktif"] - row["sudah_dicatat"] for row in progress)
    cols = st.columns(4)
    cols[0].metric("Siswa Aktif", active)
    cols[1].metric("Siswa Nonaktif", inactive)
    cols[2].metric("Jumlah Kelas", class_count)
    cols[3].metric("Belum Dicatat", missing_today)
    st.subheader("Progres Absensi per Kelas")
    table = pd.DataFrame(progress)
    if not table.empty:
        table["kelengkapan"] = table.apply(
            lambda row: f"{row['sudah_dicatat']/row['siswa_aktif']:.0%}" if row["siswa_aktif"] else "-",
            axis=1,
        )
        st.dataframe(table.rename(columns={
            "nama_kelas":"Kelas", "siswa_aktif":"Siswa Aktif",
            "sudah_dicatat":"Sudah Dicatat", "kelengkapan":"Kelengkapan",
        }), hide_index=True)


def owner_dashboard():
    if st.session_state.role != ROLE_OWNER:
        st.error("Dashboard Pemilik/Kepala hanya untuk role Pemilik/Kepala.")
        return
    st.title("Dashboard Pemilik/Kepala")
    st.caption("Data historis dummy ditandai pada keterangan absensi untuk simulasi dashboard.")
    total = q("SELECT COUNT(*) jumlah FROM siswa WHERE status_siswa='Aktif'")[0]["jumlah"]
    monthly_rows = q("""SELECT substr(tanggal,1,7) AS bulan,
                              COUNT(*) AS tercatat,
                              SUM(CASE WHEN status IN ('Hadir','Terlambat') THEN 1 ELSE 0 END) AS hadir,
                              SUM(CASE WHEN status='Alpa' THEN 1 ELSE 0 END) AS alpa
                           FROM absensi
                           WHERE tanggal >= date('now','start of month','-5 months')
                           GROUP BY substr(tanggal,1,7) ORDER BY bulan""")
    monthly = {row["bulan"]: row for row in monthly_rows}
    current_month = date.today().strftime("%Y-%m")
    summary = monthly.get(current_month, {"tercatat": 0, "hadir": 0, "alpa": 0})
    cols = st.columns(4)
    cols[0].metric("Siswa Aktif", total)
    cols[1].metric("Kehadiran Bulan Ini", f"{summary['hadir']/summary['tercatat']:.1%}" if summary["tercatat"] else "-")
    cols[2].metric("Alpa Bulan Ini", summary["alpa"] or 0)
    cols[3].metric("Catatan Bulan Ini", summary["tercatat"] or 0)

    months = []
    current = date.today().replace(day=1)
    for offset in range(5, -1, -1):
        month_number = current.month - offset
        year = current.year
        while month_number <= 0:
            month_number += 12
            year -= 1
        key = f"{year:04d}-{month_number:02d}"
        row = monthly.get(key, {"tercatat": 0, "hadir": 0, "alpa": 0})
        months.append({
            "Bulan": key,
            "Tingkat Kehadiran": row["hadir"] / row["tercatat"] if row["tercatat"] else 0,
            "Jumlah Alpa": row["alpa"] or 0,
        })
    trend = pd.DataFrame(months).set_index("Bulan")
    st.subheader("Tren Kehadiran 6 Bulan")
    st.line_chart(trend["Tingkat Kehadiran"], y_label="Proporsi kehadiran")
    st.bar_chart(trend["Jumlah Alpa"], y_label="Jumlah alpa")

def attendance_page():
    role=st.session_state.role
    if role not in (ROLE_PETUGAS,ROLE_ADMIN):
        st.error("Hanya Petugas dan Kepala yang dapat mencatat absensi."); return
    st.title("Catat Absensi")
    classes=q("SELECT id_kelas,nama_kelas,tingkat FROM kelas ORDER BY tingkat,nama_kelas")
    options={f"{r['nama_kelas']} (Tingkat {r['tingkat']})":r["id_kelas"] for r in classes}
    c1,c2=st.columns(2); class_label=c1.selectbox("Kelas",list(options)); tanggal=c2.date_input("Tanggal",value=date.today()).isoformat()
    class_id=options[class_label]
    students=q("SELECT nis,nama_siswa FROM siswa WHERE id_kelas=? AND status_siswa='Aktif' ORDER BY nama_siswa",(class_id,))
    existing={r["nis"]:r for r in q("SELECT a.nis,a.status,a.keterangan FROM absensi a JOIN siswa s ON s.nis=a.nis WHERE s.id_kelas=? AND s.status_siswa='Aktif' AND a.tanggal=?",(class_id,tanggal))}
    rows=[{"NIS":r["nis"],"Nama Siswa":r["nama_siswa"],"Status":existing.get(r["nis"],{}).get("status","Hadir"),"Keterangan":existing.get(r["nis"],{}).get("keterangan") or ""} for r in students]
    disabled=["NIS","Nama Siswa"]
    if role==ROLE_PETUGAS and existing:
        disabled += ["Status","Keterangan"]
        st.warning("Petugas tidak dapat mengubah catatan yang sudah tersimpan.")
    edited=st.data_editor(pd.DataFrame(rows),hide_index=True,disabled=disabled,column_config={"Status":st.column_config.SelectboxColumn(options=STATUS,required=True)})
    allowed=role==ROLE_ADMIN or (role==ROLE_PETUGAS and not existing)
    if st.button("Simpan Absensi",disabled=not allowed):
        with db() as conn:
            for r in edited.to_dict("records"):
                if r["NIS"] in existing:
                    conn.execute("UPDATE absensi SET status=?,keterangan=? WHERE nis=? AND tanggal=?",(r["Status"],r["Keterangan"] or None,r["NIS"],tanggal))
                else:
                    conn.execute("INSERT INTO absensi(nis,tanggal,status,keterangan) VALUES (?,?,?,?)",(r["NIS"],tanggal,r["Status"],r["Keterangan"] or None))
        st.success("Absensi berhasil disimpan."); st.rerun()

def history_page():
    st.title("Riwayat dan Rekap")
    rows=q("SELECT a.tanggal,s.nis,s.nama_siswa,k.nama_kelas,a.status,COALESCE(a.keterangan,'') keterangan FROM absensi a JOIN siswa s ON s.nis=a.nis JOIN kelas k ON k.id_kelas=s.id_kelas ORDER BY a.tanggal DESC,s.nama_siswa")
    st.dataframe(pd.DataFrame(rows),hide_index=True)

def student_page():
    st.title("Data Siswa")
    role=st.session_state.role
    if role not in (ROLE_PETUGAS,ROLE_ADMIN):
        st.error("Tidak memiliki kewenangan membuka data siswa."); return
    rows=q("SELECT s.nis,s.nama_siswa,k.nama_kelas,s.status_siswa FROM siswa s JOIN kelas k ON k.id_kelas=s.id_kelas ORDER BY k.nama_kelas,s.nama_siswa")
    st.dataframe(pd.DataFrame(rows).rename(columns={"nis":"NIS","nama_siswa":"Nama Siswa","nama_kelas":"Kelas","status_siswa":"Status"}),hide_index=True)
    if role==ROLE_ADMIN:
        st.subheader("Tambah Siswa Baru")
        classes=q("SELECT id_kelas,nama_kelas FROM kelas ORDER BY nama_kelas")
        class_options={r["nama_kelas"]:r["id_kelas"] for r in classes}
        nis=st.text_input("NIS",key="form_nis_baru")
        nama=st.text_input("Nama Siswa",key="form_nama_siswa_baru")
        gender=st.selectbox("Jenis Kelamin",["L","P"],key="form_gender_siswa_baru")
        kelas=st.selectbox("Kelas",list(class_options),key="form_kelas_siswa_baru") if class_options else None
        if st.button("Tambah Siswa",type="primary",key="tombol_tambah_siswa_baru"):
            if not nis.strip() or not nama.strip() or not kelas:
                st.error("NIS, nama, dan kelas wajib diisi.")
            else:
                try:
                    run("INSERT INTO siswa(nis,nama_siswa,jenis_kelamin,id_kelas) VALUES (?,?,?,?)",(nis.strip(),nama.strip(),gender,class_options[kelas]))
                    st.success("Siswa baru berhasil ditambahkan."); st.rerun()
                except sqlite3.IntegrityError:
                    st.error("NIS sudah digunakan.")

        st.subheader("Status Siswa")
        student_options = {
            f"{row['nis']} - {row['nama_siswa']} ({row['status_siswa']})": row
            for row in q("SELECT nis,nama_siswa,status_siswa FROM siswa ORDER BY nama_siswa")
        }
        if student_options:
            label = st.selectbox("Pilih siswa", list(student_options), key="status_select_student")
            selected = student_options[label]
            new_status = st.selectbox(
                "Status",
                ["Aktif", "Nonaktif"],
                index=0 if selected["status_siswa"] == "Aktif" else 1,
                key="status_value_student",
            )
            if st.button("Simpan Status", key="save_student_status"):
                run("UPDATE siswa SET status_siswa=? WHERE nis=?", (new_status, selected["nis"]))
                st.success("Status siswa diperbarui. Identitas dan riwayat tetap terkunci.")
                st.rerun()

def class_page():
    st.title("Data Kelas")
    role=st.session_state.role
    if role not in (ROLE_PETUGAS,ROLE_ADMIN):
        st.error("Tidak memiliki kewenangan membuka data kelas."); return
    rows=q("SELECT k.nama_kelas,k.tingkat,COUNT(s.nis) jumlah_siswa FROM kelas k LEFT JOIN siswa s ON s.id_kelas=k.id_kelas GROUP BY k.id_kelas,k.nama_kelas,k.tingkat")
    st.dataframe(pd.DataFrame(rows).rename(columns={"nama_kelas":"Nama Kelas","tingkat":"Tingkat","jumlah_siswa":"Jumlah Siswa"}),hide_index=True)
    if role==ROLE_ADMIN:
        st.subheader("Tambah Kelas Baru")
        nama=st.text_input("Nama Kelas",placeholder="Contoh: XII-1",key="form_nama_kelas_baru")
        tingkat=st.selectbox("Tingkat",["X","XI","XII"],key="form_tingkat_kelas_baru")
        if st.button("Tambah Kelas",type="primary",key="tombol_tambah_kelas_baru"):
            if not nama.strip():
                st.error("Nama kelas wajib diisi.")
            else:
                try:
                    run("INSERT INTO kelas(nama_kelas,tingkat) VALUES (?,?)",(nama.strip(),tingkat))
                    st.success("Kelas baru berhasil ditambahkan."); st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Nama kelas sudah digunakan.")

def account_page():
    if st.session_state.role!=ROLE_ADMIN:
        st.error("Mengelola akun hanya tersedia untuk Admin Sekolah."); return
    st.title("Kelola Akun Petugas")
    name=st.text_input("Nama Lengkap"); username=st.text_input("Nama Pengguna"); role=ROLE_PETUGAS; st.text_input("Peran",value=role,disabled=True); password=st.text_input("Kata Sandi Awal",type="password")
    if st.button("Tambah Akun"):
        if not name.strip() or not username.strip() or len(password)<6:
            st.error("Nama, username, dan kata sandi minimal 6 karakter wajib diisi.")
        else:
            try:
                run("INSERT INTO akun(username,nama_lengkap,peran,kata_sandi,wajib_ganti_password) VALUES (?,?,?,?,1)",(username.strip(),name.strip(),role,hash_password(password)))
                st.success("Akun berhasil ditambahkan."); st.rerun()
            except sqlite3.IntegrityError:
                st.error("Nama pengguna sudah digunakan.")

def password_page(force=False):
    st.title("Ganti Kata Sandi")
    if force:
        st.info("Ganti password awal sebelum menggunakan sistem.")
    old=st.text_input("Kata sandi lama",type="password"); new=st.text_input("Kata sandi baru",type="password"); repeat=st.text_input("Ulangi kata sandi baru",type="password")
    if st.button("Simpan Kata Sandi"):
        if len(new)<6:
            st.error("Kata sandi baru minimal 6 karakter.")
        elif new!=repeat:
            st.error("Konfirmasi kata sandi tidak sama.")
        else:
            user=q("SELECT kata_sandi FROM akun WHERE id_akun=?",(st.session_state.user_id,))[0]
            if not verify_password(old,user["kata_sandi"]):
                st.error("Kata sandi lama salah.")
            else:
                run("UPDATE akun SET kata_sandi=?,wajib_ganti_password=0 WHERE id_akun=?",(hash_password(new),st.session_state.user_id))
                st.session_state["must_change_password"] = False
                st.success("Kata sandi berhasil diganti."); st.rerun()

init_db()
if not st.session_state.get("authenticated"):
    login_page(); st.stop()
role=st.session_state.role
if st.session_state.get("must_change_password"):
    password_page(force=True); st.stop()
with st.sidebar:
    st.header("Sistem Absensi"); st.caption(f"{st.session_state.name} ({role})")
    if role==ROLE_PETUGAS: menu_items=["Dashboard Petugas","Absensi","Riwayat","Data Siswa","Data Kelas","Ganti Kata Sandi"]
    elif role==ROLE_ADMIN: menu_items=["Dashboard Admin Sekolah","Absensi","Riwayat","Data Siswa","Data Kelas","Kelola Akun","Ganti Kata Sandi"]
    else: menu_items=["Dashboard Pemilik/Kepala","Riwayat","Ganti Kata Sandi"]
    menu=st.radio("Menu",menu_items,label_visibility="collapsed")
    if st.button("Keluar"):
        st.session_state.clear(); st.rerun()

if menu=="Dashboard Petugas": petugas_dashboard()
elif menu=="Dashboard Admin Sekolah": admin_dashboard()
elif menu=="Dashboard Pemilik/Kepala": owner_dashboard()
elif menu=="Absensi": attendance_page()
elif menu=="Riwayat": history_page()
elif menu=="Data Siswa": student_page()
elif menu=="Data Kelas": class_page()
elif menu=="Kelola Akun": account_page()
elif menu=="Ganti Kata Sandi": password_page()
