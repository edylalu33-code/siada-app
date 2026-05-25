"""
Auth module untuk admin login SiADa
Dengan keamanan bcrypt, flask-login, dan RATE LIMITING
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from functools import wraps
import bcrypt
import sqlite3
import re
from datetime import datetime, timedelta

# Buat blueprint untuk routing auth
auth_bp = Blueprint('auth', __name__)

# Inisialisasi Login Manager (akan di-register di app.py)
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Silakan login terlebih dahulu untuk mengakses halaman ini'
login_manager.login_message_category = 'warning'

# ========== RATE LIMITING ==========
# Dictionary untuk melacak percobaan login per IP
login_attempts = {}


def is_rate_limited(ip):
    """Cek apakah IP terkena rate limiting"""
    if ip in login_attempts:
        attempts, last_attempt = login_attempts[ip]
        # Reset setelah 15 menit
        if datetime.now() - last_attempt > timedelta(minutes=15):
            del login_attempts[ip]
            return False
        return attempts >= 5
    return False


def record_failed_attempt(ip):
    """Catat percobaan login gagal"""
    if ip in login_attempts:
        attempts, _ = login_attempts[ip]
        login_attempts[ip] = (attempts + 1, datetime.now())
    else:
        login_attempts[ip] = (1, datetime.now())


def reset_login_attempts(ip):
    """Reset percobaan login setelah sukses"""
    if ip in login_attempts:
        del login_attempts[ip]


# ========== FUNGSI DATABASE LOKAL ==========

def dict_factory(cursor, row):
    """Convert row ke dictionary"""
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d


def get_db():
    """Mendapatkan koneksi database - fungsi lokal"""
    conn = sqlite3.connect('database.db')
    conn.row_factory = dict_factory
    return conn


# ========== MODEL USER ==========

class User(UserMixin):
    """Model User untuk Flask-Login"""
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash
    
    def get_id(self):
        return str(self.id)


# ========== LOADER USER ==========

@login_manager.user_loader
def load_user(user_id):
    """Load user dari database berdasarkan ID"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    
    if user_data:
        return User(
            user_data['id'], 
            user_data['username'], 
            user_data['password_hash']
        )
    return None


# ========== INISIALISASI DATABASE AUTH ==========

def init_auth_db():
    """Buat tabel users jika belum ada, dan buat default admin"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Buat tabel users
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')
    
    # Cek apakah ada user
    cursor.execute("SELECT COUNT(*) as count FROM users")
    result = cursor.fetchone()
    count = result['count'] if result else 0
    
    if count == 0:
        # Buat default admin
        # username: admin
        # password: admin123
        password_hash = bcrypt.hashpw(b'admin123', bcrypt.gensalt())
        cursor.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            ('admin', password_hash.decode('utf-8'))
        )
        conn.commit()
        print("\n" + "=" * 60)
        print("🔐 DEFAULT ADMIN USER CREATED")
        print("   Username: admin")
        print("   Password: admin123")
        print("   ⚠️  SEGERA GANTI PASSWORD SETELAH LOGIN! ⚠️")
        print("=" * 60 + "\n")
    
    conn.close()


def update_last_login(user_id):
    """Update waktu terakhir login user"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET last_login = ? WHERE id = ?",
        (datetime.now().isoformat(), user_id)
    )
    conn.commit()
    conn.close()


# ========== DECORATOR ==========

def admin_required(f):
    """Decorator untuk route yang hanya bisa diakses user yang sudah login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Silakan login terlebih dahulu', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


# ========== VALIDASI PASSWORD ==========

def validate_password(password):
    """
    Validasi kekuatan password
    Returns: (is_valid, message)
    """
    if len(password) < 6:
        return False, "Password minimal 6 karakter"
    if len(password) > 100:
        return False, "Password maksimal 100 karakter"
    
    # Cek kompleksitas password
    has_upper = re.search(r'[A-Z]', password)
    has_lower = re.search(r'[a-z]', password)
    has_digit = re.search(r'[0-9]', password)
    
    if not (has_upper and has_lower and has_digit):
        return False, "Password harus mengandung huruf besar, huruf kecil, dan angka"
    
    return True, "Password valid"


# ========== ROUTES AUTHENTICATION ==========

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Halaman login dengan rate limiting"""
    # Jika sudah login, redirect ke home
    if current_user.is_authenticated:
        flash('Anda sudah login', 'info')
        return redirect(url_for('index'))
    
    # Dapatkan IP address pengunjung
    ip_address = request.remote_addr
    
    # Cek rate limiting
    if is_rate_limited(ip_address):
        flash('Terlalu banyak percobaan login. Coba lagi setelah 15 menit.', 'danger')
        return render_template('login.html')
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        # Validasi input tidak kosong
        if not username or not password:
            flash('Username dan password harus diisi', 'danger')
            return render_template('login.html')
        
        # Cari user di database
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user_data = cursor.fetchone()
        conn.close()
        
        # Verifikasi password dengan bcrypt
        if user_data:
            stored_hash = user_data['password_hash'].encode('utf-8')
            if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
                # Login sukses - reset rate limiting
                reset_login_attempts(ip_address)
                
                user = User(
                    user_data['id'], 
                    user_data['username'], 
                    user_data['password_hash']
                )
                login_user(user, remember=False)
                update_last_login(user_data['id'])
                
                flash(f'Selamat datang, {username}!', 'success')
                
                # Redirect ke halaman sebelumnya jika ada
                next_page = request.args.get('next')
                if next_page and next_page.startswith('/'):
                    return redirect(next_page)
                return redirect(url_for('index'))
        
        # Login gagal - catat percobaan
        record_failed_attempt(ip_address)
        
        # Hitung sisa percobaan
        if ip_address in login_attempts:
            attempts, _ = login_attempts[ip_address]
            remaining = 5 - attempts
            flash(f'Username atau password salah. {remaining} percobaan tersisa.', 'danger')
        else:
            flash('Username atau password salah', 'danger')
    
    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    """Logout user"""
    username = current_user.username
    logout_user()
    flash(f'Anda telah logout, {username}', 'info')
    return redirect(url_for('index'))


@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """Halaman ganti password"""
    if request.method == 'POST':
        old_password = request.form.get('old_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Validasi input
        if not old_password or not new_password or not confirm_password:
            flash('Semua field harus diisi', 'danger')
            return render_template('change_password.html')
        
        # Cek konfirmasi password
        if new_password != confirm_password:
            flash('Password baru tidak cocok', 'danger')
            return render_template('change_password.html')
        
        # Validasi kekuatan password baru
        is_valid, msg = validate_password(new_password)
        if not is_valid:
            flash(msg, 'danger')
            return render_template('change_password.html')
        
        # Verifikasi password lama
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE id = ?", (current_user.id,))
        user_data = cursor.fetchone()
        conn.close()
        
        if not user_data:
            flash('User tidak ditemukan', 'danger')
            return redirect(url_for('auth.logout'))
        
        stored_hash = user_data['password_hash'].encode('utf-8')
        if not bcrypt.checkpw(old_password.encode('utf-8'), stored_hash):
            flash('Password lama salah', 'danger')
            return render_template('change_password.html')
        
        # Update password baru
        new_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_hash.decode('utf-8'), current_user.id)
        )
        conn.commit()
        conn.close()
        
        flash('Password berhasil diubah! Silakan login kembali', 'success')
        logout_user()
        return redirect(url_for('auth.login'))
    
    return render_template('change_password.html')