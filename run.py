"""
File untuk production dengan Waitress
"""

from waitress import serve
from app import app

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 SiADa berjalan dalam mode PRODUCTION")
    print("=" * 50)
    print("")
    print("📱 Aplikasi berjalan di:")
    print("   http://127.0.0.1:5000")
    print("   http://localhost:5000")
    print("   http://[IP-ANDA]:5000 (akses dari komputer lain)")
    print("")
    print("⚠️  Tekan CTRL+C untuk menghentikan")
    print("=" * 50)
    
    # Jalankan dengan Waitress (production server)
    serve(app, host='0.0.0.0', port=5000, threads=4)