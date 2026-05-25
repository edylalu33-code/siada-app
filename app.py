"""
SiADa - Sistem Informasi Aduan Kerawanan Kawasan
VERSION: 3.0 WITH AUTHENTICATION & SECURITY FIXES
"""

from flask import Flask, render_template, request, redirect, url_for, flash, Response, jsonify, session, send_file
from flask_login import LoginManager, login_required, current_user
import sqlite3
from datetime import datetime
import csv
import os
import secrets
import re
from functools import wraps
from dotenv import load_dotenv
import hashlib
import hmac
import io

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Konfigurasi keamanan
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('PRODUCTION', 'false').lower() == 'true'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600 * 8  # 8 jam

# Import auth module
from auth import auth_bp, login_manager, init_auth_db, admin_required

# Register blueprint auth
app.register_blueprint(auth_bp)

# Inisialisasi login manager
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Silakan login terlebih dahulu untuk mengakses halaman ini'
login_manager.login_message_category = 'warning'

# PDF dinonaktifkan (kompatibel Windows tanpa Pango)
WEASYPRINT_AVAILABLE = False
print("⚠️  Mode: PDF dinonaktifkan (kompatibel dengan Windows)")
print("💡 Gunakan tombol 'Cetak' -> Ctrl+P -> Save as PDF untuk export")


# ========== HELPER FUNCTION ==========

def get_legal_status(laporan):
    """
    Status hukum terpusat
    Returns dict dengan label, class, icon, description
    """
    if laporan.get('status_p21') == 1:
        return {
            'label': 'P-21', 
            'class': 'badge-p21-yes', 
            'icon': '⚖️', 
            'description': 'Sudah masuk tahap P-21 (Perkara Pidana)'
        }
    elif laporan.get('stage_p21') == 'process':
        return {
            'label': 'Pra-P21', 
            'class': 'badge-p21-pra', 
            'icon': '⚙️', 
            'description': 'Sedang dalam proses P-21'
        }
    elif laporan.get('status') == 'Selesai' and laporan.get('status_p21') == 0:
        return {
            'label': 'Non-Pidana', 
            'class': 'badge-p21-non-pidana', 
            'icon': '✅', 
            'description': 'Selesai tanpa jalur pidana'
        }
    elif 'Penyidikan' in (laporan.get('tindak_lanjut') or ''):
        return {
            'label': 'Pra-P21', 
            'class': 'badge-p21-pra', 
            'icon': '🔍', 
            'description': 'Tahap penyidikan, belum P-21'
        }
    else:
        return {
            'label': 'Proses', 
            'class': 'badge-p21-proses', 
            'icon': '⏳', 
            'description': 'Dalam proses penanganan'
        }


def sanitize_input(text, max_length=500):
    """
    Sanitasi input untuk mencegah XSS dan SQL Injection
    """
    if not text:
        return ''
    
    if len(text) > max_length:
        text = text[:max_length]
    
    text = text.replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    text = text.replace('"', '&quot;')
    text = text.replace("'", '&#39;')
    
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    
    return text.strip()


def validate_coordinates(lat, lng):
    """Validasi koordinat geografis"""
    try:
        lat_f = float(lat)
        lng_f = float(lng)
        return -90 <= lat_f <= 90 and -180 <= lng_f <= 180
    except (ValueError, TypeError):
        return False


def dict_factory(cursor, row):
    """Convert row ke dictionary"""
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d


def get_db():
    """Mendapatkan koneksi database"""
    conn = sqlite3.connect('database.db')
    conn.row_factory = dict_factory
    return conn


def log_activity(user_id, action, details=''):
    """Log aktivitas user untuk audit trail"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        username = ''
        if user_id:
            cursor.execute("SELECT username FROM users WHERE id = ?", (user_id,))
            user = cursor.fetchone()
            if user:
                username = user['username']
        
        cursor.execute(
            "INSERT INTO audit_log (user_id, username, action, details) VALUES (?, ?, ?, ?)",
            (user_id, username, action, details)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Log error: {e}")


# ========== INISIALISASI DATABASE ==========

def init_db():
    """Inisialisasi database utama"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS laporan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tanggal_aduan TEXT NOT NULL,
            tipologi TEXT NOT NULL,
            lokasi TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            perihal TEXT NOT NULL,
            tanggal_penanganan TEXT,
            tindak_lanjut TEXT,
            status TEXT DEFAULT 'Proses',
            register TEXT,
            aduan TEXT,
            status_p21 INTEGER DEFAULT 0,
            tanggal_p21 TEXT,
            tanggal_pelimpahan TEXT,
            instansi_p21 TEXT,
            stage_p21 TEXT,
            nomor_p21 TEXT,
            catatan_p21 TEXT,
            icon_id TEXT,
            last_updated TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_tipologi ON laporan(tipologi)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_status ON laporan(status)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_tanggal ON laporan(tanggal_aduan)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_tanggal_p21 ON laporan(tanggal_p21)')
    
    conn.commit()
    conn.close()
    print("✅ Database utama siap")


# ========== DECORATOR ==========

def handle_errors(f):
    """Error handler decorator"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except sqlite3.Error as e:
            flash(f'Database error: {str(e)}', 'danger')
            return redirect(url_for('index'))
        except Exception as e:
            print(f"Error: {e}")
            flash(f'Terjadi kesalahan: {str(e)}', 'danger')
            return redirect(url_for('index'))
    return decorated_function


# ========== ROUTES PUBLIC (Tanpa Login) ==========

@app.route('/')
@handle_errors
def index():
    """Halaman utama dengan peta dan daftar laporan"""
    filter_tipologi = request.args.get('filter_tipologi', '')
    filter_status = request.args.get('filter_status', '')
    filter_stage_p21 = request.args.get('filter_stage_p21', '')
    
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM laporan WHERE 1=1"
    params = []
    
    if filter_tipologi:
        query += " AND tipologi = ?"
        params.append(filter_tipologi)
    if filter_status:
        query += " AND status = ?"
        params.append(filter_status)
    if filter_stage_p21:
        if filter_stage_p21 == 'none':
            query += " AND (stage_p21 IS NULL OR stage_p21 = '')"
        else:
            query += " AND stage_p21 = ?"
            params.append(filter_stage_p21)
    
    query += " ORDER BY tanggal_aduan DESC"
    cursor.execute(query, params)
    data = cursor.fetchall()
    conn.close()
    
    return render_template('index.html', 
                          laporan=data,
                          filter_tipologi=filter_tipologi,
                          filter_status=filter_status,
                          filter_stage_p21=filter_stage_p21,
                          get_legal_status=get_legal_status)


@app.route('/detail/<int:id>')
@handle_errors
def detail(id):
    """Detail laporan"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM laporan WHERE id=?", (id,))
    data = cursor.fetchone()
    conn.close()
    
    if not data:
        flash('Laporan tidak ditemukan!', 'danger')
        return redirect(url_for('index'))
    
    return render_template('detail.html', laporan=data, get_legal_status=get_legal_status)


@app.route('/dashboard')
@handle_errors
def dashboard():
    """Dashboard statistik"""
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM laporan WHERE 1=1"
    params = []
    
    if start_date:
        query += " AND tanggal_aduan >= ?"
        params.append(start_date)
    if end_date:
        query += " AND tanggal_aduan <= ?"
        params.append(end_date)
    
    cursor.execute(query, params)
    data = cursor.fetchall()
    
    total_laporan = len(data)
    proses_count = sum(1 for d in data if d.get('status') == 'Proses')
    selesai_count = sum(1 for d in data if d.get('status') == 'Selesai')
    p21_count = sum(1 for d in data if d.get('status_p21') == 1)
    
    stage_counts = {}
    for d in data:
        stage = d.get('stage_p21') or 'none'
        stage_counts[stage] = stage_counts.get(stage, 0) + 1
    
    tipologi_dict = {}
    for d in data:
        tipologi = d.get('tipologi', 'Unknown')
        tipologi_dict[tipologi] = tipologi_dict.get(tipologi, 0) + 1
    
    top_tipologi = None
    if tipologi_dict:
        top_tipologi_nama = max(tipologi_dict, key=tipologi_dict.get)
        top_tipologi = {'nama': top_tipologi_nama, 'jumlah': tipologi_dict[top_tipologi_nama]}
    
    monthly_dict = {}
    for d in data:
        tanggal = d.get('tanggal_aduan', '')
        if tanggal and len(tanggal) >= 7:
            bulan_tahun = tanggal[:7]
            monthly_dict[bulan_tahun] = monthly_dict.get(bulan_tahun, 0) + 1
    
    sorted_months = sorted(monthly_dict.keys())
    monthly_data = {'labels': sorted_months, 'values': [monthly_dict[m] for m in sorted_months]}
    
    cursor.execute("""
        SELECT strftime('%Y', tanggal_p21) as tahun, COUNT(*) as jumlah 
        FROM laporan 
        WHERE tanggal_p21 IS NOT NULL AND tanggal_p21 != '' 
        GROUP BY tahun
    """)
    p21_by_year_rows = cursor.fetchall()
    p21_by_year = {}
    for row in p21_by_year_rows:
        tahun = int(row['tahun']) if row['tahun'] else None
        if tahun:
            p21_by_year[tahun] = row['jumlah']
    
    conn.close()
    
    return render_template('dashboard.html',
                          total_laporan=total_laporan,
                          proses_count=proses_count,
                          selesai_count=selesai_count,
                          p21_count=p21_count,
                          non_p21_count=total_laporan - p21_count,
                          stage_counts=stage_counts,
                          top_tipologi=top_tipologi,
                          tipologi_dict=tipologi_dict,
                          monthly_data=monthly_data,
                          start_date=start_date,
                          end_date=end_date,
                          p21_by_year=p21_by_year)


@app.route('/cetak')
@handle_errors
def cetak_laporan():
    """Cetak laporan dalam HTML"""
    filter_tipologi = request.args.get('filter_tipologi', '')
    filter_status = request.args.get('filter_status', '')
    filter_stage_p21 = request.args.get('filter_stage_p21', '')
    
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM laporan WHERE 1=1"
    params = []
    
    if filter_tipologi:
        query += " AND tipologi = ?"
        params.append(filter_tipologi)
    if filter_status:
        query += " AND status = ?"
        params.append(filter_status)
    if filter_stage_p21:
        if filter_stage_p21 == 'none':
            query += " AND (stage_p21 IS NULL OR stage_p21 = '')"
        else:
            query += " AND stage_p21 = ?"
            params.append(filter_stage_p21)
    
    query += " ORDER BY tanggal_aduan DESC"
    cursor.execute(query, params)
    data = cursor.fetchall()
    conn.close()
    
    total = len(data)
    proses = sum(1 for d in data if d.get('status') == 'Proses')
    selesai = sum(1 for d in data if d.get('status') == 'Selesai')
    p21 = sum(1 for d in data if d.get('status_p21') == 1)
    
    tipologi_summary = {}
    for d in data:
        tip = d.get('tipologi', 'Lainnya')
        tipologi_summary[tip] = tipologi_summary.get(tip, 0) + 1
    
    info_cetak = {
        'tanggal_cetak': datetime.now().strftime('%d %B %Y %H:%M:%S'),
        'total_data': total,
        'jumlah_proses': proses,
        'jumlah_selesai': selesai,
        'jumlah_p21': p21,
        'filter_tipologi': filter_tipologi or 'Semua',
        'filter_status': filter_status or 'Semua',
        'filter_stage': filter_stage_p21 or 'Semua',
        'tipologi_summary': tipologi_summary
    }
    
    return render_template('laporan_cetak.html', laporan=data, info_cetak=info_cetak)


# ========== ROUTES PROTECTED (Perlu Login) ==========

@app.route('/tambah', methods=['GET', 'POST'])
@login_required
@handle_errors
def tambah():
    """Tambah laporan baru"""
    if request.method == 'POST':
        tanggal_aduan = sanitize_input(request.form.get('tanggal_aduan', ''))
        tipologi = sanitize_input(request.form.get('tipologi', ''))
        lokasi = sanitize_input(request.form.get('lokasi', ''))
        
        try:
            lat = float(request.form.get('lat', 0))
            lng = float(request.form.get('lng', 0))
            if not validate_coordinates(lat, lng):
                flash('Koordinat tidak valid! Pilih lokasi pada peta.', 'danger')
                return render_template('tambah.html')
        except (ValueError, TypeError):
            flash('Latitude/Longitude harus berupa angka!', 'danger')
            return render_template('tambah.html')
        
        perihal = sanitize_input(request.form.get('perihal', ''), 1000)
        tanggal_penanganan = sanitize_input(request.form.get('tanggal_penanganan')) or None
        tindak_lanjut = sanitize_input(request.form.get('tindak_lanjut'), 500) or None
        status = sanitize_input(request.form.get('status', 'Proses'))
        register = sanitize_input(request.form.get('register')) or None
        aduan = sanitize_input(request.form.get('aduan')) or None
        status_p21 = 1 if request.form.get('status_p21') == 'on' else 0
        tanggal_p21 = sanitize_input(request.form.get('tanggal_p21')) or None
        tanggal_pelimpahan = sanitize_input(request.form.get('tanggal_pelimpahan')) or None
        instansi_p21 = sanitize_input(request.form.get('instansi_p21')) or None
        stage_p21 = sanitize_input(request.form.get('stage_p21')) or None
        nomor_p21 = sanitize_input(request.form.get('nomor_p21')) or None
        catatan_p21 = sanitize_input(request.form.get('catatan_p21'), 500) or None
        icon_id = sanitize_input(request.form.get('icon_id')) or None
        last_updated = datetime.now().isoformat()

        if not tanggal_aduan:
            flash('Tanggal aduan harus diisi!', 'danger')
            return render_template('tambah.html')
        if not tipologi:
            flash('Tipologi harus dipilih!', 'danger')
            return render_template('tambah.html')
        if not lokasi:
            flash('Lokasi harus diisi!', 'danger')
            return render_template('tambah.html')
        if not perihal or len(perihal.strip()) < 10:
            flash('Perihal aduan minimal 10 karakter!', 'danger')
            return render_template('tambah.html')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO laporan (
                tanggal_aduan, tipologi, lokasi, lat, lng, perihal, 
                tanggal_penanganan, tindak_lanjut, status,
                register, aduan, status_p21, tanggal_p21, tanggal_pelimpahan,
                instansi_p21, stage_p21, nomor_p21, catatan_p21, icon_id, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (tanggal_aduan, tipologi, lokasi, lat, lng, perihal, 
              tanggal_penanganan, tindak_lanjut, status,
              register, aduan, status_p21, tanggal_p21, tanggal_pelimpahan,
              instansi_p21, stage_p21, nomor_p21, catatan_p21, icon_id, last_updated))
        conn.commit()
        conn.close()
        
        log_activity(current_user.id, 'CREATE', f'Menambah laporan: {tipologi} di {lokasi}')
        flash('Laporan berhasil ditambahkan!', 'success')
        return redirect(url_for('index'))
    
    return render_template('tambah.html')


@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@handle_errors
def edit(id):
    """Edit laporan"""
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        tanggal_aduan = sanitize_input(request.form.get('tanggal_aduan', ''))
        tipologi = sanitize_input(request.form.get('tipologi', ''))
        lokasi = sanitize_input(request.form.get('lokasi', ''))
        
        try:
            lat = float(request.form.get('lat', 0))
            lng = float(request.form.get('lng', 0))
            if not validate_coordinates(lat, lng):
                flash('Koordinat tidak valid!', 'danger')
                return redirect(url_for('edit', id=id))
        except ValueError:
            flash('Latitude/Longitude harus berupa angka!', 'danger')
            return redirect(url_for('edit', id=id))
        
        perihal = sanitize_input(request.form.get('perihal', ''), 1000)
        tanggal_penanganan = sanitize_input(request.form.get('tanggal_penanganan')) or None
        tindak_lanjut = sanitize_input(request.form.get('tindak_lanjut'), 500) or None
        status = sanitize_input(request.form.get('status', 'Proses'))
        register = sanitize_input(request.form.get('register')) or None
        aduan = sanitize_input(request.form.get('aduan')) or None
        status_p21 = 1 if request.form.get('status_p21') == 'on' else 0
        tanggal_p21 = sanitize_input(request.form.get('tanggal_p21')) or None
        tanggal_pelimpahan = sanitize_input(request.form.get('tanggal_pelimpahan')) or None
        instansi_p21 = sanitize_input(request.form.get('instansi_p21')) or None
        stage_p21 = sanitize_input(request.form.get('stage_p21')) or None
        nomor_p21 = sanitize_input(request.form.get('nomor_p21')) or None
        catatan_p21 = sanitize_input(request.form.get('catatan_p21'), 500) or None
        icon_id = sanitize_input(request.form.get('icon_id')) or None
        last_updated = datetime.now().isoformat()

        cursor.execute('''
            UPDATE laporan SET
                tanggal_aduan=?, tipologi=?, lokasi=?, lat=?, lng=?, perihal=?,
                tanggal_penanganan=?, tindak_lanjut=?, status=?,
                register=?, aduan=?, status_p21=?, tanggal_p21=?, tanggal_pelimpahan=?,
                instansi_p21=?, stage_p21=?, nomor_p21=?, catatan_p21=?, icon_id=?, last_updated=?
            WHERE id=?
        ''', (tanggal_aduan, tipologi, lokasi, lat, lng, perihal,
              tanggal_penanganan, tindak_lanjut, status,
              register, aduan, status_p21, tanggal_p21, tanggal_pelimpahan,
              instansi_p21, stage_p21, nomor_p21, catatan_p21, icon_id, last_updated, id))
        conn.commit()
        conn.close()
        
        log_activity(current_user.id, 'UPDATE', f'Mengedit laporan ID: {id}')
        flash('Laporan berhasil diperbarui!', 'success')
        return redirect(url_for('index'))

    cursor.execute("SELECT * FROM laporan WHERE id=?", (id,))
    data = cursor.fetchone()
    conn.close()
    
    if not data:
        flash('Laporan tidak ditemukan!', 'danger')
        return redirect(url_for('index'))
    
    return render_template('edit.html', laporan=data)


@app.route('/hapus/<int:id>')
@login_required
@handle_errors
def hapus(id):
    """Hapus laporan"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT tipologi, lokasi FROM laporan WHERE id=?", (id,))
    data = cursor.fetchone()
    
    cursor.execute("DELETE FROM laporan WHERE id=?", (id,))
    conn.commit()
    conn.close()
    
    if data:
        log_activity(current_user.id, 'DELETE', f'Menghapus laporan: {data["tipologi"]} di {data["lokasi"]}')
    
    flash('Laporan berhasil dihapus!', 'success')
    return redirect(url_for('index'))


@app.route('/export/csv')
@login_required
@handle_errors
def export_csv():
    """Export data ke CSV"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM laporan ORDER BY tanggal_aduan DESC")
    data = cursor.fetchall()
    
    if not data:
        flash('Tidak ada data untuk diexport!', 'warning')
        return redirect(url_for('index'))
    
    columns = list(data[0].keys())
    conn.close()
    
    log_activity(current_user.id, 'EXPORT', 'Export data ke CSV')
    
    def generate():
        yield ','.join(columns) + '\n'
        for row in data:
            processed = []
            for col in columns:
                cell = row.get(col, '')
                cell_str = str(cell) if cell is not None else ''
                if ',' in cell_str or '"' in cell_str or '\n' in cell_str:
                    cell_str = '"' + cell_str.replace('"', '""') + '"'
                processed.append(cell_str)
            yield ','.join(processed) + '\n'
    
    return Response(generate(), mimetype='text/csv', 
                   headers={"Content-Disposition": "attachment;filename=laporan.csv"})


@app.route('/export/excel')
@login_required
@handle_errors
def export_excel():
    """Export data ke Excel (XLSX)"""
    try:
        import pandas as pd
        import io
        from flask import send_file
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM laporan ORDER BY tanggal_aduan DESC")
        data = cursor.fetchall()
        conn.close()
        
        if not data:
            flash('Tidak ada data untuk diexport!', 'warning')
            return redirect(url_for('index'))
        
        df = pd.DataFrame(data)
        
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Laporan SiADa', index=False)
            
            stats_data = {
                'Total Laporan': [len(df)],
                'Proses': [len(df[df['status'] == 'Proses']) if 'status' in df.columns else 0],
                'Selesai': [len(df[df['status'] == 'Selesai']) if 'status' in df.columns else 0],
                'P-21': [len(df[df['status_p21'] == 1]) if 'status_p21' in df.columns else 0],
                'Tanggal Export': [datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
            }
            stats_df = pd.DataFrame(stats_data)
            stats_df.to_excel(writer, sheet_name='Statistik', index=False)
            
            if 'tipologi' in df.columns:
                tipologi_counts = df['tipologi'].value_counts().reset_index()
                tipologi_counts.columns = ['Tipologi', 'Jumlah']
                tipologi_counts.to_excel(writer, sheet_name='Per Tipologi', index=False)
        
        output.seek(0)
        
        log_activity(current_user.id, 'EXPORT', 'Export data ke Excel')
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'laporan_siada_{datetime.now().strftime("%Y%m%d")}.xlsx'
        )
        
    except ImportError:
        flash('Fitur Excel membutuhkan pandas & openpyxl. Jalankan: pip install pandas openpyxl', 'warning')
        return redirect(url_for('export_csv'))
    except Exception as e:
        flash(f'Gagal export Excel: {str(e)}', 'danger')
        return redirect(url_for('index'))


@app.route('/export/pdf')
@handle_errors
def export_pdf():
    """PDF dinonaktifkan - redirect ke cetak"""
    flash('Fitur PDF dinonaktifkan. Gunakan tombol "Cetak" lalu Ctrl+P > Save as PDF', 'info')
    return redirect(url_for('cetak_laporan'))


# ========== API ROUTES ==========

@app.route('/api/laporan')
@handle_errors
def api_laporan():
    """API untuk mendapatkan data laporan (public)"""
    filter_tipologi = request.args.get('tipologi', '')
    conn = get_db()
    cursor = conn.cursor()
    if filter_tipologi:
        cursor.execute("SELECT * FROM laporan WHERE tipologi = ? ORDER BY tanggal_aduan DESC", (filter_tipologi,))
    else:
        cursor.execute("SELECT * FROM laporan ORDER BY tanggal_aduan DESC")
    data = cursor.fetchall()
    conn.close()
    return jsonify(data)


@app.route('/api/p21-stats')
@handle_errors
def api_p21_stats():
    """API untuk statistik P-21 (public dengan cache)"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT strftime('%Y', tanggal_p21) as tahun, COUNT(*) as jumlah 
        FROM laporan 
        WHERE tanggal_p21 IS NOT NULL AND tanggal_p21 != '' 
        GROUP BY tahun
    """)
    p21_by_year_rows = cursor.fetchall()
    p21_by_year = {}
    for row in p21_by_year_rows:
        tahun = int(row['tahun']) if row['tahun'] else None
        if tahun:
            p21_by_year[tahun] = row['jumlah']
    
    cursor.execute("SELECT COUNT(*) as total FROM laporan WHERE status_p21 = 1")
    total_p21 = cursor.fetchone()['total']
    conn.close()
    
    response = jsonify({'p21_by_year': p21_by_year, 'total_p21': total_p21})
    response.headers['Cache-Control'] = 'public, max-age=300'
    return response


# ========== BACKUP ROUTES ==========

@app.route('/backup')
@login_required
@handle_errors
def backup_list():
    """Halaman daftar backup"""
    try:
        from backup_db import list_backups, get_db_size, get_backup_count, verify_database_integrity
        
        backups = list_backups()
        db_size = get_db_size()
        backup_count = get_backup_count()
        db_integrity = verify_database_integrity()
        
        return render_template('backup_list.html', 
                              backups=backups,
                              db_size=db_size,
                              backup_count=backup_count,
                              db_integrity=db_integrity)
    except ImportError:
        flash('Modul backup belum tersedia', 'warning')
        return redirect(url_for('index'))


@app.route('/backup/create')
@login_required
@handle_errors
def backup_create():
    """Buat backup manual"""
    try:
        from backup_db import create_backup
        
        success, path, message = create_backup()
        
        if success:
            flash(f'✅ {message}', 'success')
        else:
            flash(f'❌ {message}', 'danger')
            
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('backup_list'))


@app.route('/backup/restore/<filename>')
@login_required
@handle_errors
def backup_restore(filename):
    """Restore dari backup"""
    try:
        from backup_db import restore_backup
        
        success, message = restore_backup(filename)
        
        if success:
            flash(f'✅ {message}', 'success')
        else:
            flash(f'❌ {message}', 'danger')
            
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('backup_list'))


@app.route('/backup/download/<filename>')
@login_required
@handle_errors
def backup_download(filename):
    """Download file backup"""
    from flask import send_file
    import os
    
    backup_path = os.path.join('backups', filename)
    
    if not os.path.exists(backup_path):
        flash('File backup tidak ditemukan!', 'danger')
        return redirect(url_for('backup_list'))
    
    log_activity(current_user.id, 'DOWNLOAD_BACKUP', f'Download backup: {filename}')
    
    return send_file(
        backup_path,
        as_attachment=True,
        download_name=filename
    )


# ========== MAIN ==========

if __name__ == '__main__':
    # Inisialisasi database
    init_db()
    init_auth_db()
    
    # Konfigurasi mode production/development
    is_production = os.environ.get('PRODUCTION', 'false').lower() == 'true'
    debug_mode = not is_production
    
    print("\n" + "=" * 70)
    print("🚀 SiADa - Sistem Informasi Aduan Kerawanan Kawasan")
    print("   Version 3.0 - With Authentication & Security")
    print("=" * 70)
    print("\n✅ Aplikasi berjalan di:")
    print("   http://127.0.0.1:5000")
    print("   http://localhost:5000")
    print("\n🔐 Admin Login (default):")
    print("   Username: admin")
    print("   Password: admin123")
    print("\n⚠️  PENTING:")
    print("   - Segera ganti password default setelah login!")
    print("   - Untuk production, set PRODUCTION=true di .env")
    print("\n📋 Fitur yang TERSEDIA:")
    print("   ✅ Peta interaktif dengan marker cluster")
    print("   ✅ CRUD data (dengan autentikasi)")
    print("   ✅ Dashboard statistik")
    print("   ✅ Export CSV & Excel")
    print("   ✅ Cetak HTML (Ctrl+P untuk PDF)")
    print("   ✅ Audit log aktivitas user")
    print("   ✅ Manajemen Backup Database")
    print("   ✅ Rate limiting login")
    print("=" * 70 + "\n")
    
    app.run(debug=debug_mode, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))