"""
IMPORT DATA FINAL - VERSION 2.0
Dengan validasi koordinat dan error handling yang lebih baik
"""

import sqlite3
from datetime import datetime
import sys

DB_PATH = 'database.db'

# ============================================
# DATA KASUS (LENGKAP DENGAN SEMUA FIELD)
# ============================================

case_data = [
    {
        "register": "11122025",
        "location": "Manggarai Barat",
        "tipologi": "Perburuan",
        "aduan": "Instansi Pemerintah",
        "trend": "Melakukan kegiatan perburuan satwa liar jenis Rusa di Taman Nasional Komodo.",
        "tindakLanjut": "Operasi gabungan",
        "lat": -8.5648,
        "lng": 119.3879,
        "tanggalLaporan": "2025-12-11",
        "tanggalPenanganan": "2025-12-11",
        "statusP21": False,
        "stageP21": None
    },
    {
        "register": "15122025",
        "location": "Labuan Bajo",
        "tipologi": "Perburuan",
        "aduan": "Instansi Pemerintah",
        "trend": "Melakukan kegiatan Penyidikan hasil operasi gabungan tanggal 11 Desember 2025",
        "tindakLanjut": "Penyidikan",
        "lat": -8.5648,
        "lng": 119.3879,
        "tanggalLaporan": "2025-12-15",
        "tanggalPenanganan": "2026-04-01",
        "statusP21": True,
        "tanggalP21": "2026-04-01",
        "tanggalPelimpahan": "2026-04-08",
        "instansiP21": "Kejaksaan Negeri Manggarai Barat",
        "stageP21": "completed",
        "nomorP21": "B-543/N.3.24/Eku.1/04/2026",
        "catatanP21": "Selanjutnya kegiatan Tahap II (Penyerahan Tersangka)"
    },
    {
        "register": "25012026",
        "location": "Mataram",
        "tipologi": "Pembalakan Liar",
        "aduan": "Instansi Pemerintah",
        "trend": "Melakukan kegiatan Penyidikan hasil pelimpahan Dinas LHK, kasus tanggal 31 Oktober 2025 terkait adanya tindak pidana Kehutanan dalam pengangkutan kayu hasil hutan.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.5838,
        "lng": 116.1069,
        "tanggalLaporan": "2025-02-15",
        "tanggalPenanganan": "2026-04-15",
        "statusP21": False,
        "stageP21": "process",
        "catatanP21": "Masih proses untuk menghadirkan terduga pemilik kayu yang mengalami kendala penolakan"
    },
    {
        "register": "21042024",
        "location": "Dompu",
        "tipologi": "Pembalakan Liar",
        "aduan": "Masyarakat",
        "trend": "Adanya pembangunan gedung penggilingan padi yang berada di kawasan hutan dengan bukti adanya Pal Batas di dalam bangunan.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.6194,
        "lng": 118.4454,
        "tanggalLaporan": "2024-10-31",
        "tanggalPenanganan": None,
        "statusP21": False,
        "stageP21": "suspected",
        "catatanP21": "penyidikan tertunda dari tahun 2024 karena berkas dikembalikan jaksa"
    },
    {
        "register": "23062024",
        "location": "Bali",
        "tipologi": "Pembalakan Liar",
        "aduan": "Masyarakat",
        "trend": "Penimbunan kayu olahan dengan jenis Rimba Campuran.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.6212,
        "lng": 115.0869,
        "tanggalLaporan": "2024-06-23",
        "tanggalPenanganan": None,
        "statusP21": False,
        "stageP21": "suspected",
        "catatanP21": "kasus yang tertunda dari tahun 2024, terkendala barang bukti yang sudah berubah"
    },
    {
        "register": "23062024",
        "location": "Kuta",
        "tipologi": "Peredaran",
        "aduan": "Masyarakat",
        "trend": "Pengangkutan Kayu olahan dengan jenis Rimba Campuran.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.623703,
        "lng": 115.157078,
        "tanggalLaporan": "2024-06-23",
        "tanggalPenanganan": None,
        "statusP21": False,
        "stageP21": "suspected",
        "catatanP21": "kasus tertunda dari tahun 2024"
    },
    {
        "register": "12022026",
        "location": "Lembata",
        "tipologi": "Pembalakan Liar",
        "aduan": "Instansi Pemerintah",
        "trend": "Petunjuk tindak lanjut laporan terkait aktivitas penebangan pohon dalam Kawasan Hutan Lindung, Verifikasi lapangan sudah dilakukan.",
        "tindakLanjut": "Pembuatan Jawaban hasil aduan",
        "lat": -8.3707,
        "lng": 123.5473,
        "tanggalLaporan": "2026-02-10",
        "tanggalPenanganan": "2026-02-18",
        "statusP21": False
    },
    {
        "register": "18022026",
        "location": "TN.Sumba",
        "tipologi": "Pertambangan",
        "aduan": "Masyarakat",
        "trend": "Aktivitas penambangan/dulang emas ilegal di dalam kawasan konservasi Taman Nasional Matalawa yang semakin intensif.",
        "tindakLanjut": "Penyelidikan",
        "lat": -10.07949,
        "lng": 120.27495,
        "tanggalLaporan": "2026-01-23",
        "tanggalPenanganan": "2026-03-05",
        "statusP21": False,
        "catatanP21": "Kasus ditangani pihak Polri setempat"
    },
    {
        "register": "18022026",
        "location": "Lombok Tengah",
        "tipologi": "Pembalakan Liar",
        "aduan": "Masyarakat",
        "trend": "Aktivitas penebangan pohon ilegal jenis Bajur di dalam kawasan hutan lindung Gunung Rinjani (RTK.01) menggunakan dua unit Chainsaw.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.61716,
        "lng": 116.30364,
        "tanggalLaporan": "2026-02-16",
        "tanggalPenanganan": "2026-04-20",
        "statusP21": False,
        "stageP21": "process"
    },
    {
        "register": "20022026",
        "location": "Sumbawa",
        "tipologi": "Pembalakan Liar",
        "aduan": "Instansi Pemerintah",
        "trend": "Penebangan kayu dalam kawasan hutan Brang Ela menggunakan chainsaw tanpa izin.",
        "tindakLanjut": "Verifikasi Lapangan",
        "lat": -8.6529,
        "lng": 117.3617,
        "tanggalLaporan": "2026-02-19",
        "tanggalPenanganan": "2026-03-04",
        "statusP21": False
    },
    {
        "register": "20022026",
        "location": "Sumbawa",
        "tipologi": "Perambahan",
        "aduan": "Instansi Pemerintah",
        "trend": "Pembukaan jalan dalam kawasan hutan Brang Ela menggunakan alat berat tanpa izin.",
        "tindakLanjut": "Verifikasi Lapangan",
        "lat": -8.6529,
        "lng": 117.3617,
        "tanggalLaporan": "2026-02-19",
        "tanggalPenanganan": "2026-03-04",
        "statusP21": False
    },
    {
        "register": "04022026",
        "location": "Nggalak Rego",
        "tipologi": "Perambahan",
        "aduan": "Instansi Pemerintah",
        "trend": "Penyidikan lanjutan (pengembangan) dari kasus sebelumnya di Kawasan hutan Nggalak Rego RTK.103 pada tahun 2025.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.3865,
        "lng": 120.2267,
        "tanggalLaporan": "2026-02-04",
        "tanggalPenanganan": "2026-05-10",
        "statusP21": False,
        "stageP21": "process",
        "catatanP21": "masih dalam pemberkasan kasus lanjutan yang sudah P21 tahun 2025"
    },
    {
        "register": "15042026",
        "location": "Denpasar",
        "tipologi": "Peredaran",
        "aduan": "Masyarakat",
        "trend": "Penyimpanan, pemilikan, pengangkutan, dan/atau perdagangan spesimen satwa dilindungi melalui media elektronik atau media lainnya tanpa izin.",
        "tindakLanjut": "Penyidikan",
        "lat": -8.3405,
        "lng": 115.0920,
        "tanggalLaporan": "2026-04-15",
        "tanggalPenanganan": "2026-04-15",
        "statusP21": False,
        "stageP21": "process",
        "catatanP21": "Belum masuk proses P-21, masih dalam tahap penyidikan"
    },
    {
        "register": "1604202601",
        "location": "Sumba Barat",
        "tipologi": "Perambahan",
        "aduan": "Instansi Pemerintah",
        "trend": "Perambahan kawasan hutan lindung untuk pertanian ladang dengan menggunakan kapak dan mesin perontok padi",
        "tindakLanjut": "Verifikasi Lapangan",
        "lat": -9.5667,
        "lng": 119.3667,
        "tanggalLaporan": "2026-04-28",
        "tanggalPenanganan": None,
        "statusP21": False
    },
    {
        "register": "04052026",
        "location": "Bima",
        "tipologi": "Pembalakan Liar",
        "aduan": "Masyarakat",
        "trend": "Telah diterima pengaduan dari H. Ismail terkait dugaan pembukaan jalan dan pembabatan hutan di kawasan hutan tutupan negara.",
        "tindakLanjut": "Verifikasi Lapangan",
        "lat": -8.4600,
        "lng": 118.7267,
        "tanggalLaporan": "2026-05-04",
        "tanggalPenanganan": None,
        "statusP21": False
    }
]

def validate_coordinates(lat, lng):
    """Validasi koordinat"""
    if lat is None or lng is None:
        return False
    try:
        lat_f = float(lat)
        lng_f = float(lng)
        return -90 <= lat_f <= 90 and -180 <= lng_f <= 180
    except (ValueError, TypeError):
        return False

def create_database():
    """Membuat database dan tabel"""
    conn = sqlite3.connect(DB_PATH)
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
            last_updated TEXT
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Database dan tabel berhasil dibuat/disiapkan")

def clear_database():
    """Kosongkan database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM laporan")
    conn.commit()
    conn.close()
    print("✅ Database dikosongkan")

def import_data():
    """Import data ke database dengan validasi"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    inserted = 0
    skipped = 0
    invalid_coords = 0
    
    print("\n" + "=" * 80)
    print("📥 MENGIMPOR DATA KE DATABASE")
    print("=" * 80)
    print(f"{'No':<4} {'Register':<14} {'Tipologi':<20} {'Lokasi':<22} {'Status':<10} {'Koordinat'}")
    print("-" * 80)
    
    for i, kasus in enumerate(case_data, 1):
        # Validasi koordinat
        lat = kasus.get('lat')
        lng = kasus.get('lng')
        
        if not validate_coordinates(lat, lng):
            invalid_coords += 1
            print(f"{i:<4} {kasus.get('register', '-'):<14} {kasus.get('tipologi', '-'):<20} {kasus.get('location', '-')[:20]:<22} {'SKIP':<10} ❌ Koordinat invalid")
            skipped += 1
            continue
        
        # Tentukan status
        if kasus.get('tanggalPenanganan'):
            status = 'Selesai'
        else:
            status = 'Proses'
        
        # Status P21
        status_p21 = 1 if kasus.get('statusP21') else 0
        
        last_updated = datetime.now().isoformat()
        
        try:
            cursor.execute('''
                INSERT INTO laporan (
                    tanggal_aduan, tipologi, lokasi, lat, lng, perihal,
                    tanggal_penanganan, tindak_lanjut, status,
                    register, aduan, status_p21, tanggal_p21,
                    tanggal_pelimpahan, instansi_p21, stage_p21,
                    nomor_p21, catatan_p21, icon_id, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                kasus.get('tanggalLaporan'),
                kasus.get('tipologi'),
                kasus.get('location'),
                float(lat),
                float(lng),
                kasus.get('trend', ''),
                kasus.get('tanggalPenanganan'),
                kasus.get('tindakLanjut'),
                status,
                kasus.get('register'),
                kasus.get('aduan'),
                status_p21,
                kasus.get('tanggalP21'),
                kasus.get('tanggalPelimpahan'),
                kasus.get('instansiP21'),
                kasus.get('stageP21'),
                kasus.get('nomorP21'),
                kasus.get('catatanP21'),
                kasus.get('register'),
                last_updated
            ))
            
            inserted += 1
            
            # Tampilkan progress
            status_icon = "✅" if status == 'Selesai' else "⏳"
            coords_icon = "✓" if validate_coordinates(lat, lng) else "✗"
            print(f"{i:<4} {kasus.get('register', '-'):<14} {kasus.get('tipologi', '-'):<20} {kasus.get('location', '-')[:20]:<22} {status_icon:<10} {coords_icon}")
            
        except Exception as e:
            skipped += 1
            print(f"{i:<4} {kasus.get('register', '-'):<14} ERROR: {str(e)[:50]}")
    
    conn.commit()
    conn.close()
    
    return inserted, skipped, invalid_coords

def verify_database():
    """Verifikasi data di database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.row_factory = sqlite3.Row
    
    # Hitung total
    cursor.execute("SELECT COUNT(*) as total FROM laporan")
    total = cursor.fetchone()['total']
    
    # Hitung koordinat valid
    cursor.execute("SELECT COUNT(*) as count FROM laporan WHERE lat != 0 AND lng != 0 AND lat IS NOT NULL AND lng IS NOT NULL")
    valid_coords = cursor.fetchone()['count']
    
    # Hitung status
    cursor.execute("SELECT status, COUNT(*) as count FROM laporan GROUP BY status")
    status_counts = cursor.fetchall()
    
    # Hitung P21
    cursor.execute("SELECT COUNT(*) as count FROM laporan WHERE status_p21 = 1")
    p21_count = cursor.fetchone()['count']
    
    # Hitung per tipologi
    cursor.execute("SELECT tipologi, COUNT(*) as count FROM laporan GROUP BY tipologi ORDER BY count DESC")
    tipologi_counts = cursor.fetchall()
    
    print("\n" + "=" * 80)
    print("📊 VERIFIKASI DATABASE")
    print("=" * 80)
    print(f"\n📁 Total laporan: {total}")
    print(f"📍 Koordinat valid: {valid_coords} dari {total}")
    print(f"⚖️ Kasus P-21: {p21_count}")
    
    print(f"\n📌 Status Penanganan:")
    for row in status_counts:
        print(f"   - {row['status']}: {row['count']}")
    
    print(f"\n📌 Distribusi Tipologi:")
    for row in tipologi_counts:
        print(f"   - {row['tipologi']}: {row['count']}")
    
    # Tampilkan sample data
    print(f"\n📋 Sample data (5 pertama):")
    cursor.execute("SELECT id, register, lokasi, lat, lng, tipologi, status FROM laporan LIMIT 5")
    samples = cursor.fetchall()
    for sample in samples:
        coords_valid = "✓" if sample['lat'] != 0 and sample['lng'] != 0 else "✗"
        print(f"   ID:{sample['id']:3} | {sample['register'] or '-':12} | {sample['lokasi'][:20]:20} | {sample['tipologi']:15} | {sample['status']:7} | {coords_valid}")
    
    conn.close()
    return total, valid_coords

if __name__ == '__main__':
    print("=" * 80)
    print("🚀 IMPORT DATA SiADa - VERSION 2.0")
    print("   Dengan validasi koordinat dan error handling")
    print("=" * 80)
    
    print(f"\n📊 Akan mengimport {len(case_data)} kasus")
    
    # Hitung kasus dengan koordinat valid
    valid_initial = sum(1 for k in case_data if validate_coordinates(k.get('lat'), k.get('lng')))
    print(f"📍 Kasus dengan koordinat valid: {valid_initial}")
    print(f"⚠️  Kasus dengan koordinat invalid: {len(case_data) - valid_initial}")
    
    # Konfirmasi
    confirm = input("\n❓ Lanjutkan import? (y/n): ")
    
    if confirm.lower() == 'y':
        # Buat database
        create_database()
        
        # Kosongkan database
        clear_database()
        
        # Import data
        inserted, skipped, invalid = import_data()
        
        # Verifikasi
        total, valid = verify_database()
        
        print("\n" + "=" * 80)
        if inserted > 0 and valid > 0:
            print("🎉 IMPORT SUKSES!")
            print(f"   ✅ {inserted} kasus berhasil diimport")
            print(f"   📍 {valid} titik koordinat siap ditampilkan di peta")
            print(f"   ⚠️  {skipped} kasus di-skip (koordinat invalid)")
            print("\n🔗 Jalankan aplikasi:")
            print("   python app.py")
            print("\n🌐 Buka browser: http://127.0.0.1:5000")
        elif inserted > 0 and valid == 0:
            print("⚠️ IMPORT BERHASIL TAPI TIDAK ADA KOORDINAT VALID!")
            print("   Data tidak akan muncul di peta.")
        else:
            print("❌ IMPORT GAGAL! Tidak ada data yang diimport.")
        print("=" * 80)
    else:
        print("❌ Import dibatalkan.")