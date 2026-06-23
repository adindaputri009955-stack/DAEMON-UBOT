import asyncio
import sqlite3
import random
import re
import os
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
import emoji

# === TOKEN BOT UTAMA (DARI BOTFATHER) ===
BOT_TOKEN = os.environ.get("8909505167:AAF-K9yaZr_tRZXsT3f9a0iSjBwHmESaUfE", "")
OWNER_ID = int(os.environ.get("35716829", 0))

# DEFAULT API UNTUK BOT KONTROL UTAMA
DEFAULT_API_ID = int(os.environ.get("35716829", 12345))
DEFAULT_API_HASH = os.environ.get("ad6b2bd3a14d50a263299013efec7c7b", "abcdef")

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, expired_date TEXT, status_reply INTEGER)')
    cursor.execute('CREATE TABLE IF NOT EXISTS accounts (user_id INTEGER PRIMARY KEY, session_string TEXT, phone TEXT, api_id INTEGER, api_hash TEXT)')
    cursor.execute('CREATE TABLE IF NOT EXISTS custom_keywords (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, keyword TEXT, response TEXT)')
    cursor.execute('CREATE TABLE IF NOT EXISTS custom_banwords (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, banword TEXT)')
    conn.commit()
    conn.close()

init_db()
bot = TelegramClient('bot_control', DEFAULT_API_ID, DEFAULT_API_HASH).start(bot_token=BOT_TOKEN)
active_userbots = {}

def is_safe_id(chat_id):
    clean_id = str(chat_id).replace("-100", "").replace("-", "")
    if clean_id and clean_id[0] in ['7', '8', '9']: return False
    return True

def has_emoji(text): return emoji.emoji_count(text) > 0

async def start_userbot_handler(user_id, session_str, api_id, api_hash):
    if user_id in active_userbots: return
    try:
        client = TelegramClient(StringSession(session_str), api_id, api_hash)
        await client.connect()
        if not await client.is_user_authorized(): return
            
        @client.on(events.NewMessage(incoming=True))
        async def on_message(event):
            conn = sqlite3.connect('database.db')
            c = conn.cursor()
            c.execute("SELECT status_reply FROM users WHERE user_id=?", (user_id,))
            udata = c.fetchone()
            
            if not udata or udata[0] == 0: 
                conn.close()
                return

            chat_id = event.chat_id
            pesan_masuk = event.raw_text or ""
            if not pesan_masuk or not has_emoji(pesan_masuk) or not is_safe_id(chat_id): 
                conn.close()
                return
            
            c.execute("SELECT banword FROM custom_banwords WHERE user_id=?", (user_id,))
            buyer_banwords = [row[0].lower() for row in c.fetchall()]
            if any(b_word in pesan_masuk.lower() for b_word in buyer_banwords):
                conn.close()
                return

            c.execute("SELECT keyword, response FROM custom_keywords WHERE user_id=?", (user_id,))
            buyer_keywords = c.fetchall()
            conn.close()

            for kw, response_text in buyer_keywords:
                if re.search(r'\b' + re.escape(kw.lower()) + r'\b', pesan_masuk.lower()):
                    try:
                        async with client.action(chat_id, 'typing'):
                            await asyncio.sleep(random.uniform(2, 4))
                        await event.reply(response_text)
                    except Exception as e:
                        laporan = f"💬 LAPORAN WTB GAGAL\n\n❌ Status: Gagal mengirim\n🔑 Keyword: {kw}\n🌐 ID: {chat_id}\n⛔ Alasan: {str(e)}"
                        await bot.send_message(user_id, laporan)
                    break
                    
        active_userbots[user_id] = client
        asyncio.create_task(client.run_until_disconnected())
    except: pass

@bot.on(events.NewMessage(pattern=r'^/addpremium (\d+)'))

async def add_premium(event):
    if event.sender_id != OWNER_ID: return
    t_user = int(event.pattern_match.group(1))
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO users VALUES (?, 'Aktif 30 Hari', 1)", (t_user,))
    conn.commit()
    conn.close()
    await event.respond(f"✅ Sukses mengaktifkan ID {t_user} menjadi Premium!")

@bot.on(events.NewMessage(pattern=r'^/start|^/menu'))
async def user_menu(event):
    uid = event.sender_id
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT status_reply FROM users WHERE user_id=?", (uid,))
    user_data = c.fetchone()
    c.execute("SELECT phone FROM accounts WHERE user_id=?", (uid,))
    acc_data = c.fetchone()
    conn.close()
    
    if not user_data:
        pesan = "👋 Halo! Selamat datang di Userbot Controller!\n\n⚠️ Menu terkunci! Kamu wajib bayar sewa premium dulu ke admin.\n\n💳 Harga: Rp 15.000 / Bulan\n🛒 Hubungi admin untuk aktivasi."
        tombol = [[Button.url("💳 Hubungi Jorie (Beli)", f"https://t.me/{OWNER_ID}")]]
        await event.respond(pesan, buttons=tombol)
        return
        
    status_bot = "🔴 NON-AKTIF" if user_data[0] == 0 else "🟢 AKTIF"
    status_dev = f"✅ Connected ({acc_data[0]})" if acc_data else "❌ Belum Hubungkan Akun"
    
    pesan_acc = f"🤖 PREMIUM PANEL 🤖\n\n📱 Status Akun: {status_dev}\n⚙️ Status Reply: {status_bot}\n\nAtur bot kamu menggunakan menu di bawah ini:"
    tombol_acc = [
        [Button.inline(f"⚙️ Saklar Reply ({'On' if user_data[0]==1 else 'Off'})", data="toggle_status")],
        [Button.inline("🔌 Sambungkan Nomor HP", data="connect_account")],
        [Button.inline("📝 Atur Keyword WTB", data="manage_keywords"), Button.inline("🚫 Atur Ban Words", data="manage_banwords")],
        [Button.inline("🔄 Refresh Menu", data="refresh_menu")]
    ]
    await event.respond(pesan_acc, buttons=tombol_acc)

@bot.on(events.CallbackQuery)
async def handle_buttons(event):
    uid = event.sender_id
    data = event.data.decode('utf-8')
    
    if data == "connect_account":
        await event.respond(
            "📝 Langkah Pertama\n\n"
            "Silahkan kirim API_ID dan API_HASH kamu dengan format berikut:\n"
            "/setapi APID_ID AP_HASH\n\n"
            "Contoh:\n"
            "/setapi 1234567 abcdef1234567890abcdef"
        )
        await event.answer()
        
    elif data == "toggle_status":
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("SELECT status_reply FROM users WHERE user_id=?", (uid,))
        curr = c.fetchone()[0]
        new_s = 0 if curr == 1 else 1
        c.execute("UPDATE users SET status_reply=? WHERE user_id=?", (new_s, uid))
        conn.commit()
        conn.close()
        await event.answer("Status Berhasil Diubah!", alert=True)
        
    elif data == "manage_keywords":
        await event.respond(
            "⚙️ PENGATURAN KEYWORD WTB\n\n"
            "• Untuk menambah keyword balas otomatis:\n"
            "/addkeyword kata_kunci | isi teks jawaban otomatis kamu\n"
            "Contoh: /addkeyword wtb netflix | Ready kak netflix premium full garansi!\n\n"
            "• Untuk melihat daftar keyword kamu saat ini:\n"
            "/listkeyword"
        )
        await event.answer()
        
    elif data == "manage_banwords":
        await event.respond(
            "🚫 PENGATURAN BAN WORDS (KATA DIHINDARI)\n\n"
            "• Untuk menambah kata kasar/kata yang ingin dilewati ubot:\n"
            "/addbanword katasensor\n"
            "Contoh: /addbanword penipu\n\n"
            "• Untuk melihat daftar kata sensor kamu saat ini:\n"
            "/listbanword"
        )
        await event.answer()
        
    elif data == "refresh_menu":
        try: await event.delete()

except: pass
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("SELECT status_reply FROM users WHERE user_id=?", (uid,))
        user_data = c.fetchone()
        c.execute("SELECT phone FROM accounts WHERE user_id=?", (uid,))
        acc_data = c.fetchone()
        conn.close()
        status_bot = "🔴 NON-AKTIF" if user_data[0] == 0 else "🟢 AKTIF"
        status_dev = f"✅ Connected ({acc_data[0]})" if acc_data else "❌ Belum Hubungkan Akun"
        pesan_acc = f"🤖 PREMIUM PANEL 🤖\n\n📱 Status Akun: {status_dev}\n⚙️ Status Reply: {status_bot}"
        tombol_acc = [
            [Button.inline(f"⚙️ Saklar Reply ({'On' if user_data[0]==1 else 'Off'})", data="toggle_status")],
            [Button.inline("🔌 Sambungkan Nomor HP", data="connect_account")],
            [Button.inline("📝 Atur Keyword WTB", data="manage_keywords"), Button.inline("🚫 Atur Ban Words", data="manage_banwords")]
        ]
        await event.respond(pesan_acc, buttons=tombol_acc)
        await event.answer()

@bot.on(events.NewMessage(pattern=r'^/addkeyword (.+?) \| (.+)'))
async def add_keyword_custom(event):
    uid = event.sender_id
    kw = event.pattern_match.group(1).strip()
    resp = event.pattern_match.group(2).strip()
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id=?", (uid,))
    if c.fetchone():
        c.execute("INSERT INTO custom_keywords (user_id, keyword, response) VALUES (?, ?, ?)", (uid, kw, resp))
        conn.commit()
        await event.respond(f"✅ Berhasil menambah kata kunci baru!\n🔑 Keyword: {kw}\n💬 Jawaban: {resp}")
    conn.close()

@bot.on(events.NewMessage(pattern=r'^/listkeyword'))
async def list_keyword_custom(event):
    uid = event.sender_id
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT keyword, response FROM custom_keywords WHERE user_id=?", (uid,))
    rows = c.fetchall()
    conn.close()
    if not rows:
        await event.respond("📭 Kamu belum menyetel kata kunci apapun.")
        return
    txt = "📋 DAFTAR KEYWORD WTB KAMU:\n\n"
    for r in rows: txt += f"🔑 {r[0]} -> 💬 {r[1]}\n"
    await event.respond(txt)

@bot.on(events.NewMessage(pattern=r'^/addbanword (.+)'))
async def add_banword_custom(event):
    uid = event.sender_id
    b_word = event.pattern_match.group(1).strip()
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id=?", (uid,))
    if c.fetchone():
        c.execute("INSERT INTO custom_banwords (user_id, banword) VALUES (?, ?)", (uid, b_word))
        conn.commit()
        await event.respond(f"🚫 Berhasil memblokir kata kasar baru: {b_word}. Jika pesan grup mengandung kata ini, bot tidak akan membalas!")
    conn.close()

@bot.on(events.NewMessage(pattern=r'^/listbanword'))
async def list_banword_custom(event):
    uid = event.sender_id
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT banword FROM custom_banwords WHERE user_id=?", (uid,))
    rows = c.fetchall()
    conn.close()
    if not rows:
        await event.respond("📭 Kamu belum memblokir kata kasar apapun.")
        return
    txt = "🚫 DAFTAR BAN WORDS KAMU:\n\n"
    for r in rows: txt += f"• {r[0]}\n"
    await event.respond(txt)

@bot.on(events.NewMessage(pattern=r'^/setapi (\d+) (.+)'))
async def set_api_user(event):
    uid = event.sender_id
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE user_id=?", (uid,))
    is_prem = c.fetchone()
    conn.close()
    if not is_prem: return

    user_api_id = int(event.pattern_match.group(1))
    user_api_hash = event.pattern_match.group(2).strip()
    conn = sqlite3.connect('database.db')

c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO accounts (user_id, api_id, api_hash) VALUES (?, ?, ?)", (uid, user_api_id, user_api_hash))
    conn.commit()
    conn.close()
    
    tombol_kontak = [[Button.request_phone("📱 Kirim Kontak HP Anda", resize=True, single_use=True)]]
    await event.respond(
        "🔮 Ultra Aktif\n"
        "⭐️ Plan : Ultra\n"
        "⏱ Durasi : 30 Hari\n\n"
        "Silahkan verifikasi akun Telegram Anda.", 
        buttons=tombol_kontak
    )

@bot.on(events.NewMessage(func=lambda e: e.media and hasattr(e.media, 'contact')))
async def handle_contact_login(event):
    uid = event.sender_id
    phone = event.media.contact.phone_number
    if not phone.startswith('+'): phone = '+' + phone

    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT api_id, api_hash FROM accounts WHERE user_id=?", (uid,))
    api_data = c.fetchone()
    conn.close()
    if not api_data or not api_data[0]: return
        
    u_api_id = api_data[0]
    u_api_hash = api_data[1]

    await event.respond("⏳ Sedang memproses dan menghubungkan ke server Telegram...")
    tc = TelegramClient(StringSession(), u_api_id, u_api_hash)
    await tc.connect()
    
    try:
        req = await tc.send_code_request(phone)
        phone_code_hash = req.phone_code_hash
        await event.respond("🛡 Verifikasi OTP\n\nMasukkan kode OTP dengan spasi (1/3)\nContoh: 1 2 3 4 5")
        
        @bot.on(events.NewMessage(chats=uid))
        async def otp_handler(oe):
            raw_otp = oe.raw_text.strip().replace(" ", "")
            if not raw_otp.isdigit(): return
            try:
                await tc.sign_in(phone, raw_otp, phone_code_hash=phone_code_hash)
                session_str = tc.session.save()
                conn = sqlite3.connect('database.db')
                c = conn.cursor()
                c.execute("UPDATE accounts SET session_string=?, phone=? WHERE user_id=?", (session_str, phone, uid))
                conn.commit()
                conn.close()
                await oe.respond("✅ Login Berhasil, gunakan tombol di bawah untuk setting WTB.")
                await oe.respond("Silahkan Pilih Menu:", buttons=[[Button.inline("⚙️ Menu Wtb", data="refresh_menu")]])
                await start_userbot_handler(uid, session_str, u_api_id, u_api_hash)
                await tc.disconnect()
                bot.remove_event_handler(otp_handler)
            except Exception as e:
                await oe.respond(f"❌ Gagal verifikasi OTP: {str(e)}")
                bot.remove_event_handler(otp_handler)
    except Exception as e: await event.respond(f"❌ Gagal: {str(e)}")

async def main():
    import threading
    from http.server import HTTPServer, BaseHTTPRequestHandler
    class D(BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"Live")
    def r(): HTTPServer(('0.0.0.0', int(os.environ.get("PORT", 8080))), D).serve_forever()
    threading.Thread(target=r, daemon=True).start()
    try:
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("SELECT a.user_id, a.session_string, a.api_id, a.api_hash FROM accounts a JOIN users u ON a.user_id = u.user_id WHERE u.status_reply = 1")
        all_active = c.fetchall()
        conn.close()
        for row in all_active:
            if row[1] and row[2]: asyncio.create_task(start_userbot_handler(row[0], row[1], row[2], row[3]))
    except: pass
    await bot.run_until_disconnected()

if name == 'main': asyncio.run(main())
