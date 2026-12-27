# -*- coding: utf-8 -*-
"""
AI Telegram Bot + Mini App (Yangi yil dizayni)
O'rnatish:  pip install -r requirements.txt
Ishga tushirish:  python bot.py

MUHIM: Token va OpenAI kalitini kodga yozmang — muhit o'zgaruvchisi (environment
variable) orqali bering, aks holda boshqalar ko'rib olishi mumkin.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import os
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup,
                           Message, WebAppInfo)
from aiohttp import ClientSession, web

# ---------------- SOZLAMALAR ----------------
BOT_TOKEN = os.getenv("BOT_TOKEN", "8867589086:AAH2wrym3XhMfRx9INas0424L5ZG7RUBOxg")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")  # platform.openai.com dan oling
CHANNEL = "@KULIYEV_FAMLIY"
CHANNEL_URL = "https://t.me/KULIYEV_FAMLIY"
ADMIN_URL = "https://t.me/kuliyev_100k"
# Mini App joylashgandan keyin shu yerga o'zingizning https manzilingizni yozing:
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com")
PORT = int(os.getenv("PORT", 8080))

logging.basicConfig(level=logging.INFO)
bot = Bot(BOT_TOKEN)
dp = Dispatcher()


# ---------------- OBUNANI TEKSHIRISH ----------------
async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        logging.exception("Obunani tekshirib bo'lmadi (bot kanalda admin emasmi?)")
        return False


def subscribe_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📌 Kanalga obuna bo'lish", url=CHANNEL_URL)],
        [InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_sub")],
    ])


def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Ilovani ochish", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton(text="📢 Reklama buyurtma qilish / Admin", url=ADMIN_URL)],
    ])


# ---------------- BOT HANDLERLARI ----------------
@dp.message(CommandStart())
async def start(message: Message):
    if not await is_subscribed(message.from_user.id):
        return await message.answer(
            "🎄 <b>Xush kelibsiz!</b> ✨\n\n"
            "Botdan foydalanishdan oldin, iltimos, kanalimizga obuna bo'ling 👇",
            reply_markup=subscribe_kb(), parse_mode="HTML",
        )
    await message.answer(
        "🎅 <b>Xush kelibsiz!</b>\n\n"
        "Men sun'iy intellektga asoslangan botman 🤖✨\n"
        "Quyidagi tugma orqali ilovani oching va menga istalgan savolingizni bering!",
        reply_markup=main_kb(), parse_mode="HTML",
    )


@dp.callback_query(F.data == "check_sub")
async def check_sub(call):
    if not await is_subscribed(call.from_user.id):
        return await call.answer("❌ Siz hali obuna bo'lmagansiz!", show_alert=True)
    await call.answer("✅ Rahmat!")
    await call.message.delete()
    await call.message.answer(
        "🎉 Obuna tasdiqlandi! Endi ilovadan foydalanishingiz mumkin 👇",
        reply_markup=main_kb(),
    )


# Agar foydalanuvchi web_app ichidan sendData yuborsa (ixtiyoriy, zaxira)
@dp.message(F.web_app_data)
async def webapp_data(message: Message):
    await message.answer(f"📩 Ilovadan xabar: {message.web_app_data.data}")


# ---------------- OPENAI BILAN SO'ZLASHISH ----------------
async def ask_chatgpt(user_text: str) -> str:
    if not OPENAI_API_KEY:
        return "⚠️ Admin hali AI kalitini sozlamagan."
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "Siz o'zbek tilida javob beruvchi do'stona AI yordamchisisiz."},
            {"role": "user", "content": user_text},
        ],
        "max_tokens": 600,
    }
    async with ClientSession() as session:
        async with session.post(url, headers=headers, json=payload, timeout=60) as resp:
            data = await resp.json()
            if resp.status != 200:
                logging.error("OpenAI xato: %s", data)
                return "❌ AI bilan bog'lanib bo'lmadi, birozdan so'ng urinib ko'ring."
            return data["choices"][0]["message"]["content"].strip()


# ---------------- TELEGRAM initData NI TEKSHIRISH ----------------
# Mini App orqali kelgan so'rov haqiqatan ham Telegram'dan ekanini tasdiqlaydi,
# shunda API'ni faqat botingiz foydalanuvchilari ishlata oladi, boshqa hech kim emas.
def check_webapp_init_data(init_data: str) -> dict | None:
    try:
        parsed = dict(parse_qsl(init_data, strict_parsing=True))
        received_hash = parsed.pop("hash", None)
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
        if calc_hash != received_hash:
            return None
        return parsed
    except Exception:
        return None


# ---------------- VEB-SERVER (MINI APP) ----------------
async def handle_index(request: web.Request):
    return web.Response(text=INDEX_HTML, content_type="text/html")


async def handle_chat(request: web.Request):
    body = await request.json()
    init_data = body.get("initData", "")
    text = (body.get("message") or "").strip()

    if not check_webapp_init_data(init_data):
        return web.json_response({"error": "unauthorized"}, status=401)
    if not text:
        return web.json_response({"error": "empty"}, status=400)

    answer = await ask_chatgpt(text)
    return web.json_response({"answer": answer})


INDEX_HTML = r"""<!doctype html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Yordamchi</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  :root{
    --bg1:#0b1026; --bg2:#141b3d; --gold:#f4c95d; --red:#e23b4e;
    --bubble-me:#1f2a52; --bubble-ai:#1a2347; --text:#eef1ff;
  }
  *{box-sizing:border-box}
  html,body{height:100%;margin:0}
  body{
    background:radial-gradient(circle at 50% 0%,var(--bg2),var(--bg1));
    color:var(--text); font-family:-apple-system,Segoe UI,Roboto,sans-serif;
    display:flex; flex-direction:column; overflow:hidden;
    padding-top:env(safe-area-inset-top,0); padding-bottom:env(safe-area-inset-bottom,0);
  }
  #snow{position:fixed; inset:0; pointer-events:none; z-index:0}
  header{
    text-align:center; padding:18px 10px 10px; position:relative; z-index:1;
  }
  header h1{margin:0; font-size:22px}
  header span{color:var(--gold)}
  #chat{
    flex:1; overflow-y:auto; padding:14px; display:flex; flex-direction:column; gap:10px;
    position:relative; z-index:1;
  }
  .msg{max-width:80%; padding:10px 14px; border-radius:16px; line-height:1.4; font-size:15px; white-space:pre-wrap}
  .me{align-self:flex-end; background:var(--bubble-me); border-bottom-right-radius:4px}
  .ai{align-self:flex-start; background:var(--bubble-ai); border-bottom-left-radius:4px; border:1px solid rgba(244,201,93,.25)}
  #bar{
    display:flex; gap:8px; padding:10px; position:relative; z-index:1;
    background:rgba(10,14,36,.7); backdrop-filter:blur(6px);
  }
  #inp{
    flex:1; border-radius:20px; border:1px solid rgba(244,201,93,.35);
    padding:12px 16px; background:#0f1530; color:var(--text); font-size:15px; outline:none;
  }
  #send{
    border:none; background:linear-gradient(135deg,var(--gold),var(--red));
    color:#1b1030; font-weight:bold; border-radius:20px; padding:0 20px; font-size:18px;
  }
  .typing{opacity:.6; font-style:italic}
</style>
</head>
<body>
<canvas id="snow"></canvas>
<header>
  <h1>🎄 <span>AI</span> Yordamchi ✨</h1>
</header>
<div id="chat">
  <div class="msg ai">🎅 Salom! Menga istalgan savolingizni yozing, javob berishga harakat qilaman 🤖✨</div>
</div>
<div id="bar">
  <input id="inp" placeholder="Xabar yozing..." />
  <button id="send">➤</button>
</div>

<script>
const tg = window.Telegram?.WebApp;
tg?.ready(); tg?.expand();

const chat = document.getElementById('chat');
const inp = document.getElementById('inp');
const send = document.getElementById('send');

function addMsg(text, who){
  const d = document.createElement('div');
  d.className = 'msg ' + who;
  d.textContent = text;
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

async function sendMessage(){
  const text = inp.value.trim();
  if(!text) return;
  addMsg(text, 'me');
  inp.value = '';
  const thinking = addMsg('✍️ yozmoqda...', 'ai');
  thinking.classList.add('typing');
  try{
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ message: text, initData: tg?.initData || '' })
    });
    const data = await res.json();
    thinking.remove();
    addMsg(data.answer || '❌ Xatolik yuz berdi.', 'ai');
  }catch(e){
    thinking.remove();
    addMsg('❌ Internetni tekshiring.', 'ai');
  }
}
send.onclick = sendMessage;
inp.addEventListener('keydown', e => { if(e.key === 'Enter') sendMessage(); });

// --- Yangi yil: qor animatsiyasi ---
const canvas = document.getElementById('snow');
const ctx = canvas.getContext('2d');
function resize(){ canvas.width = innerWidth; canvas.height = innerHeight; }
resize(); addEventListener('resize', resize);
const flakes = Array.from({length:60}, () => ({
  x: Math.random()*innerWidth, y: Math.random()*innerHeight,
  r: Math.random()*2.5+1, s: Math.random()*1+0.4
}));
function drawSnow(){
  ctx.clearRect(0,0,canvas.width,canvas.height);
  ctx.fillStyle = 'rgba(244,201,93,0.8)';
  for(const f of flakes){
    ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, Math.PI*2); ctx.fill();
    f.y += f.s; if(f.y > innerHeight){ f.y = -5; f.x = Math.random()*innerWidth; }
  }
  requestAnimationFrame(drawSnow);
}
drawSnow();
</script>
</body>
</html>"""


# ---------------- ISHGA TUSHIRISH ----------------
async def run_web():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_post("/api/chat", handle_chat)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info("Veb-server %s portda ishga tushdi", PORT)


async def run_bot():
    await dp.start_polling(bot)


async def main():
    await asyncio.gather(run_web(), run_bot())


if __name__ == "__main__":
    asyncio.run(main())
