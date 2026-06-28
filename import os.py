import os
import io
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from google import genai
from google.genai import types

# -------------------------------------------------------------
# MASUKKAN TOKEN KAMU DI SINI
TELEGRAM_TOKEN = "8380723353:AAEDGK0EPwiSuxKmelAgiQK0CPsn-xFw7sY"
GEMINI_API_KEY = "AQ.Ab8RN6IuLiyyhRL3P2XPmpJ4XogL0E_xDLN1qFAVV0c1QPNsZQ"
# -------------------------------------------------------------

# Inisialisasi Google GenAI Client
ai_client = genai.Client(api_key=GEMINI_API_KEY)

# Kamus sementara untuk menyimpan teks struk terakhir berdasarkan ID user
USER_STRUK_CACHE = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Perintah /start saat bot pertama kali dibuka"""
    await update.message.reply_text(
        "Halo! Selamat datang di Bot Toko Transfer Agung Cell.\n\n"
        "Silahkan kirim screenshot bukti transfer m-banking kamu, "
        "dan aku akan otomatis mengubahnya menjadi teks struk siap cetak!"
    )

async def proses_bukti_transfer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Fungsi untuk memproses foto bukti transfer yang dikirim user"""
    status_message = await update.message.reply_text("Sedang membaca gambar bukti transfer, mohon tunggu...")
    user_id = update.message.from_user.id

    # DATA REKENING TOKOMU (PERMANEN)
    BANK_PENGIRIM = "BANK BRI"
    NOREK_PENGIRIM = "4862-****-****-534"
    NAMA_PENGIRIM = "AHMAD AGUNG SETYAWAN"

    try:
        foto_file = await update.message.photo[-1].get_file()
        foto_bytes = await foto_file.download_as_bytearray()
        
        image_part = types.Part.from_bytes(
            data=bytes(foto_bytes),
            mime_type="image/jpeg"
        )

        prompt = (
            "Kamu adalah sistem OCR toko transfer. Tugasmu membaca gambar bukti transfer ini.\n"
            "Ambil data berikut dari gambar dan tampilkan teks aslinya saja dengan format persis seperti ini:\n"
            "BANK_TUJUAN: [Isi Nama Bank/E-Wallet Tujuan]\n"
            "REKENING_TUJUAN: [Isi No Rekening/HP Tujuan]\n"
            "NAMA_PENERIMA: [Isi Nama Penerima]\n"
            "NOMINAL: [Isi Nominal Transfer]\n"
            "WAKTU: [Isi Tanggal & Waktu]\n\n"
            "Hanya berikan 5 baris data itu saja tanpa karakter pembuka atau penutup lain."
        )

        response = ai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[image_part, prompt]
        )

        lines = response.text.strip().split('\n')
        data_ocr = {"BANK_TUJUAN": "", "REKENING_TUJUAN": "", "NAMA_PENERIMA": "", "NOMINAL": "", "WAKTU": ""}

        for line in lines:
            if ":" in line:
                key, val = line.split(":", 1)
                if key.strip() in data_ocr:
                    data_ocr[key.strip()] = val.strip()

        # Susun struk final (Format PAS 32 Karakter agar tidak turun ke bawah)
        # Pembagian: Kolom Kiri (16 Karakter) + Kolom Kanan (:>16 Karakter) = 32 Karakter
        # Susun struk final (Format PAS 32 Karakter, Dijamin Rata Kanan-Kiri Sempurna)
        # Susun struk final (Format Baru: Dijamin Rapi & Bebas Teks Jebol Kebawah)
        struk_final = (
            f"======== BUKTI TRANSFER ========\n\n"
            f"        TOKO AGUNG CELL         \n"
            f"     JALAN IR. SUTAMI NO.4      \n"
            f"================================\n"
            f"DATA PENGIRIM:\n"
            f"Bank/E-Wallet:\n"
            f"{BANK_PENGIRIM:>32}\n"
            f"No. Rekening:\n"
            f"{NOREK_PENGIRIM:>32}\n"  # Ditaruh di bawahnya, bebas mentok kanan 32 karakter
            f"Nama Pengirim:\n"
            f"{NAMA_PENGIRIM:>32}\n\n"  # Ditaruh di bawahnya, nama panjang gak akan memotong kiri
            f"--------------------------------\n"
            f"DATA PENERIMA:\n"
            f"Bank/E-Wallet:\n"
            f"{data_ocr['BANK_TUJUAN']:>32}\n"
            f"No. Rekening:\n"
            f"{data_ocr['REKENING_TUJUAN']:>32}\n"  # Ditaruh di bawahnya agar nomor utuh lurus kanan
            f"Nama Penerima:\n"
            f"{data_ocr['NAMA_PENERIMA']:>32}\n"    # Ditaruh di bawahnya agar nama utuh lurus kanan
            f"Nominal:\n"
            f"{data_ocr['NOMINAL']:>32}\n"  # Nominal pendek tetap aman 1 baris
            f"Waktu:\n"
            f"{data_ocr['WAKTU']:>32}\n\n"          # Waktu yang panjang ditaruh di bawahnya agar rapi
            f"=========== SUKSES ============="
        )
        
        # Simpan teks struk ke memori laptop berdasarkan ID pengguna
        USER_STRUK_CACHE[user_id] = struk_final

        await status_message.delete()

        # Kirim struk teks murni ke chat Telegram
        await update.message.reply_text(struk_final)

        # Membuat tombol perintah rahasia (bukan tombol link web)
        keyboard = [
            [InlineKeyboardButton("🖨️ KIRIM FILE CETAK RAWBT", callback_data="cetak_rawbt")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text("Klik tombol di bawah ini untuk memunculkan file cetak:", reply_markup=reply_markup)

    except Exception as e:
        print(f"Detail Error: {e}")
        await update.message.reply_text("Maaf, terjadi kesalahan saat memproses gambar.")

async def handle_tombol_cetak(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Fungsi yang merespon ketika tombol 'KIRIM FILE CETAK RAWBT' diklik"""
    query = update.callback_query
    await query.answer() # Beritahu Telegram tombol sudah direspon
    user_id = query.from_user.id

    # Ambil teks struk terakhir milik user ini
    struk_teks = USER_STRUK_CACHE.get(user_id)

    if struk_teks:
        # Ubah teks struk menjadi file virtual 'struk_agung_cell.txt' di dalam memori laptop
        file_virtual = io.BytesIO(struk_teks.encode('utf-8'))
        file_virtual.name = "struk_agung_cell.txt"

        # Kirim langsung filenya ke chat Telegram HP kamu
        await query.message.reply_document(
            document=file_virtual,
            caption="Silakan buka file ini dan pilih aplikasi RawBT untuk langsung mencetak!"
        )
    else:
        await query.message.reply_text("Struk tidak ditemukan. Silakan kirim foto bukti transfer baru.")

def main():
    """Menjalankan bot Telegram"""
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, proses_bukti_transfer))
    # Daftarkan handler khusus untuk membaca klik tombol perintah
    app.add_handler(CallbackQueryHandler(handle_tombol_cetak, pattern="cetak_rawbt"))

    print("Bot Toko Transfer Agung Cell sedang berjalan...")
    app.run_polling()

if __name__ == '__main__':
    main()