"""
Backup Database Otomatis untuk SiADa
Menjalankan backup setiap hari dan membersihkan backup lama (>30 hari)
"""

import sqlite3
import shutil
import os
from datetime import datetime, timedelta

# Konfigurasi
DB_PATH = 'database.db'
BACKUP_DIR = 'backups'
MAX_BACKUP_AGE_DAYS = 30  # Hapus backup lebih dari 30 hari


def ensure_backup_dir():
    """Pastikan folder backup ada"""
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
        print(f"📁 Folder backup dibuat: {BACKUP_DIR}")
        return True
    return False


def get_db_size():
    """Dapatkan ukuran database dalam KB/MB"""
    if os.path.exists(DB_PATH):
        size_bytes = os.path.getsize(DB_PATH)
        if size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.2f} MB"
    return "0 KB"


def verify_database_integrity():
    """Verifikasi integritas database sebelum backup"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA integrity_check")
        result = cursor.fetchone()
        conn.close()
        return result[0] == 'ok'
    except Exception as e:
        print(f"❌ Verifikasi database gagal: {e}")
        return False


def get_backup_count():
    """Hitung jumlah file backup yang ada"""
    if not os.path.exists(BACKUP_DIR):
        return 0
    return len([f for f in os.listdir(BACKUP_DIR) if f.startswith('database_backup_') and f.endswith('.db')])


def cleanup_old_backups():
    """Hapus backup yang lebih lama dari MAX_BACKUP_AGE_DAYS"""
    if not os.path.exists(BACKUP_DIR):
        return 0
    
    cutoff_date = datetime.now() - timedelta(days=MAX_BACKUP_AGE_DAYS)
    deleted_count = 0
    
    for filename in os.listdir(BACKUP_DIR):
        if filename.startswith('database_backup_') and filename.endswith('.db'):
            filepath = os.path.join(BACKUP_DIR, filename)
            file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            
            if file_mtime < cutoff_date:
                os.remove(filepath)
                deleted_count += 1
                print(f"   🗑️ Hapus backup lama: {filename}")
    
    return deleted_count


def create_backup():
    """
    Membuat backup database dengan timestamp
    Returns: (success, backup_path, message)
    """
    try:
        # Pastikan database ada
        if not os.path.exists(DB_PATH):
            return False, None, "Database tidak ditemukan!"
        
        # Verifikasi integritas database
        if not verify_database_integrity():
            return False, None, "Integritas database bermasalah! Backup dibatalkan."
        
        # Pastikan folder backup ada
        ensure_backup_dir()
        
        # Buat nama file backup dengan timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f'database_backup_{timestamp}.db'
        backup_path = os.path.join(BACKUP_DIR, backup_filename)
        
        # Copy database
        shutil.copy2(DB_PATH, backup_path)
        
        # Verifikasi backup berhasil
        if os.path.exists(backup_path):
            backup_size = os.path.getsize(backup_path)
            original_size = os.path.getsize(DB_PATH)
            
            if backup_size == original_size:
                # Hapus backup lama
                deleted = cleanup_old_backups()
                
                return True, backup_path, f"Backup berhasil! Ukuran: {get_db_size()} | Backup: {get_backup_count()} file"
            else:
                os.remove(backup_path)
                return False, None, "Ukuran backup tidak sesuai dengan database asli!"
        
        return False, None, "Gagal membuat backup"
        
    except Exception as e:
        return False, None, f"Error: {str(e)}"


def list_backups():
    """Daftar semua file backup yang tersedia"""
    if not os.path.exists(BACKUP_DIR):
        return []
    
    backups = []
    for filename in os.listdir(BACKUP_DIR):
        if filename.startswith('database_backup_') and filename.endswith('.db'):
            filepath = os.path.join(BACKUP_DIR, filename)
            mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            size = os.path.getsize(filepath)
            backups.append({
                'name': filename,
                'path': filepath,
                'date': mtime.strftime('%Y-%m-%d %H:%M:%S'),
                'size': f"{size / 1024:.1f} KB" if size < 1024*1024 else f"{size / (1024*1024):.2f} MB"
            })
    
    # Urutkan dari yang terbaru
    backups.sort(key=lambda x: x['date'], reverse=True)
    return backups


def restore_backup(backup_filename):
    """
    Restore database dari file backup
    Warning: Ini akan MENIMPA database saat ini!
    """
    backup_path = os.path.join(BACKUP_DIR, backup_filename)
    
    if not os.path.exists(backup_path):
        return False, "File backup tidak ditemukan!"
    
    try:
        # Backup database saat ini sebelum restore (sebagai safety)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safety_backup = f'database_before_restore_{timestamp}.db'
        shutil.copy2(DB_PATH, safety_backup)
        print(f"📦 Safety backup dibuat: {safety_backup}")
        
        # Restore dari backup
        shutil.copy2(backup_path, DB_PATH)
        
        # Verifikasi
        if verify_database_integrity():
            return True, f"Restore berhasil dari {backup_filename}"
        else:
            # Restore gagal, kembalikan ke safety backup
            shutil.copy2(safety_backup, DB_PATH)
            return False, "Restore gagal, database dikembalikan ke kondisi sebelumnya"
            
    except Exception as e:
        return False, f"Error: {str(e)}"


if __name__ == '__main__':
    """Jika dijalankan langsung, buat backup manual"""
    print("=" * 50)
    print("💾 SiADa Database Backup Tool")
    print("=" * 50)
    print(f"📁 Database: {DB_PATH}")
    print(f"📊 Ukuran database: {get_db_size()}")
    print(f"🔍 Verifikasi integritas: {'✅ OK' if verify_database_integrity() else '❌ GAGAL'}")
    print("-" * 50)
    
    success, path, message = create_backup()
    
    if success:
        print(f"✅ {message}")
        print(f"📁 Lokasi: {path}")
        print(f"📂 Total backup: {get_backup_count()} file")
    else:
        print(f"❌ {message}")
    
    print("=" * 50)