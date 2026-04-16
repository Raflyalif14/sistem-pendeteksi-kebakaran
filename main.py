from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import asyncio
import json
import random
import jwt
from datetime import datetime, timedelta
import urllib.request
import urllib.parse
from contextlib import asynccontextmanager

# --- KONFIGURASI KEAMANAN & JWT ---
SECRET_KEY = "pbl-sem-6-rahasia-banget"
ALGORITHM = "HS256"

# --- KONFIGURASI TELEGRAM ---
TELEGRAM_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN_HERE"
CHAT_ID = "YOUR_CHAT_ID_HERE"
THROTTLE_SECONDS = 30
last_telegram_sent_time = None

app = FastAPI(title="PBL Sem 6 - Sistem Risiko Kebakaran")
templates = Jinja2Templates(directory="templates")

# ==========================================
# FUNGSI BACKEND: NOTIFIKASI TELEGRAM
# ==========================================
def kirim_notifikasi_telegram(status_alert: str, prob: float, suhu: float, asap: float):
    global last_telegram_sent_time
    now = datetime.now()
    
    # 1. THROTTLING (Mencegah Spam Notifikasi)
    if last_telegram_sent_time is not None:
        if (now - last_telegram_sent_time).total_seconds() < THROTTLE_SECONDS:
            print("Telegram notifikasi ditahan (Throttling aktif).")
            return

    # 2. FORMAT PESAN
    pesan = (
        f"🚨 PERINGATAN {status_alert.upper()}! 🚨\n\n"
        f"Sensor mendeteksi anomali tinggi di ruangan.\n"
        f"Probabilitas Akhir : {prob}%\n"
        f"Suhu Lingkungan    : {suhu}°C\n"
        f"Kepadatan Asap     : {asap}%\n"
        f"Waktu Kejadian     : {now.strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    # 3. KIRIM KE TELEGRAM (JIKA TOKEN BERUBAH DARI PLACEHOLDER)
    if TELEGRAM_TOKEN != "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": CHAT_ID, "text": pesan}).encode("utf-8")
        try:
            req = urllib.request.Request(url, data=data)
            with urllib.request.urlopen(req) as response:
                print("Berhasil mengirim notifikasi ke Telegram!")
                last_telegram_sent_time = now
        except Exception as e:
            print(f"Gagal mengirim ke Telegram: {e}")
    else:
        # Jika masih placeholder, cetak di konsol saja sebagai Mock-up
        print("\n--- [MOCK TELEGRAM] ---")
        print(pesan)
        print("-----------------------\n")
        last_telegram_sent_time = now

# ==========================================
# DEPENDENCY: CEK OTENTIKASI & JWT COOKIE
# ==========================================
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=2)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user_from_cookie(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        if token.startswith("Bearer "):
            token = token[7:]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        return username
    except jwt.PyJWTError:
        return None

# ==========================================
# RUTING & ENDPOINT (UI / PAGES)
# ==========================================
@app.get("/")
async def get_dashboard(request: Request):
    """
    Halaman utama Dashboard. Dilindungi oleh deteksi Cookie.
    """
    user = await get_current_user_from_cookie(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("index.html", {"request": request, "username": user})

@app.get("/login")
async def get_login_page(request: Request):
    """ Halaman antarmuka Login """
    # Jika sudah login, lempar ke dashboard
    user = await get_current_user_from_cookie(request)
    if user:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
async def login_process(request: Request):
    """ Proses data POST Login """
    form = await request.form()
    username = form.get("username")
    password = form.get("password")
    
    # Kredensial Hardcoded (Admin / Admin)
    if username == "admin" and password == "admin":
        access_token = create_access_token(data={"sub": username})
        response = RedirectResponse(url="/", status_code=302)
        response.set_cookie(key="access_token", value=f"Bearer {access_token}", httponly=True)
        return response
        
    return templates.TemplateResponse("login.html", {"request": request, "error": "Username atau kata sandi tidak valid."})

@app.get("/logout")
async def logout():
    """ Menghantarkan user keluar dan menghapus token JWT dari cookie """
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("access_token")
    return response

# ==========================================
# KONEKSI WEBSOCKET & LOGIKA DIAGNOSTIK AI
# ==========================================
@app.websocket("/ws/sensor")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    try:
        while True:
            # 1. SENSOR DATA (TELEMETRI)
            # Menyimulasikan sensor Suhu (DHT22) & Asap (MQ-2)
            suhu = round(random.uniform(25.0, 60.0), 1)
            asap = round(random.uniform(0.0, 100.0), 1)
            
            # --- START AI LOGIC MOCKUP ---
            # 2A. LOGIKA XGBOOST (Simulasi Prediksi Berbasis Numerik)
            # TIM AI: Ganti variabel 'base_prob' ini dengan load_model XGBoost kalian.
            # pred_xgboost = xgboost_model.predict([[suhu, asap]]) dst...
            base_prob = min(max(((suhu - 25) / 35 * 60) + (asap * 0.4), 0), 100)
            prob_xgboost = round(min(max(base_prob + random.uniform(-10.0, 10.0), 0), 100), 1)
            
            # 2B. LOGIKA YOLOv8 (Simulasi Computer Vision)
            # TIM AI: Di tahap produksi riil, YOLO berjalan di thread terpisah membaca feed RTSP. 
            # Hasil probabilitas object detection "Fire" / "Smoke" dimasukkan kesini.
            prob_yolo = round(min(max(base_prob + random.uniform(-15.0, 15.0), 0), 100), 1)
            
            # 3. DATA FUSION (Penggabungan Multi-Modal)
            prob_akhir = round((prob_yolo + prob_xgboost) / 2, 1)
            # --- END AI LOGIC MOCKUP ---
            
            # 4. PENENTUAN STATUS & PERINGATAN LOG
            if prob_akhir < 40:
                status = "Aman"
            elif prob_akhir < 70:
                status = "Waspada"
            else:
                status = "Bahaya"
                
            log_message = ""
            if status in ["Waspada", "Bahaya"]:
                log_message = f"Anomali terdeteksi: Suhu mencapai {suhu}°C, Asap {asap}%. Prob Akhir {prob_akhir}%."
                
                # TRIGGER TELEGRAM NOTIFICATION (Jika Bahaya)
                if status == "Bahaya":
                    # Menjalankan fungsi block (urllib) ke background agar tidak menjeda WS
                    asyncio.create_task(asyncio.to_thread(kirim_notifikasi_telegram, status, prob_akhir, suhu, asap))
                
            data = {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "suhu": suhu,
                "asap": asap,
                "prob_yolo": prob_yolo,
                "prob_xgboost": prob_xgboost,
                "prob_akhir": prob_akhir,
                "status": status,
                "log_message": log_message
            }
            
            await websocket.send_text(json.dumps(data))
            await asyncio.sleep(2) # Refresh Rate 2 Detik
            
    except WebSocketDisconnect:
        print("Client WebSocket disconnected")
