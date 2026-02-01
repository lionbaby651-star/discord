import websocket, json, socks, socket, threading, time, asyncio, html, aiohttp, os
from flask import Flask
from threading import Thread
from collections import deque
from datetime import datetime

# --- 1. SILENT WEB SERVER ---
app = Flask('')
@app.route('/')
def home(): return "<h1>System Status: Operational</h1>"
def run_web(): app.run(host='0.0.0.0', port=10000)
def keep_alive(): Thread(target=run_web, daemon=True).start()

# --- 2. PROXY CONFIG ---
PROXY_LIST = [
    {"ip": "107.181.161.81", "port": 4145},
    {"ip": "142.54.228.193", "port": 4145},
    {"ip": "104.37.135.145", "port": 4145},
    {"ip": "104.37.135.146", "port": 4145},
    {"ip": "104.37.135.147", "port": 4145}
]
idx = 0

def apply_proxy():
    global idx
    if os.name == 'posix' and not os.environ.get('RENDER'): return 
    p = PROXY_LIST[idx]
    socks.set_default_proxy(socks.SOCKS5, p['ip'], p['port'])
    socket.socket = socks.socksocket
    idx = (idx + 1) % len(PROXY_LIST)

# --- 3. CONFIG & KEYWORDS ---
USER_TOKEN = 'NDkxMTI5NDM5NzI0MjQwOTA3.GOp0zW.IL4MAg7MjN2H7fkSui-1vrRWXt_eNlnCeeQ9Cw'
TG_TOKEN = '7993814468:AAHU4Il4XrMlnrk-wvYvDy40-cg4tVtJrqc'
TG_CHAT_ID = '-1003350151538'

GUILD_NAMES = {} 
JOIN_CACHE = deque(maxlen=200)

KEYWORDS = [
    "unable", "swap", "stake", "stucked", "connect", "problem", "claim", 
    "hi everyone", "mistake", "token", "rewards", "balance", "not showing", 
    "wallet", "how to", "question", "issue", "any admin", "can’t find", 
    "help", "support", "bridge", "stuck", "pending", "failed", "error"
]

# --- 4. TELEGRAM PHOTO ENGINE ---
async def send_tg_photo(caption, user_id, avatar_hash, username):
    photo_url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.png?size=512" if avatar_hash else "https://cdn.discordapp.com/embed/avatars/0.png"
    
    # This creates the "Copy" button seen in your screenshot
    # Note: Telegram Bot API uses 'inline_keyboard'
    payload = {
        "chat_id": TG_CHAT_ID,
        "photo": photo_url,
        "caption": caption,
        "parse_mode": "HTML",
        "reply_markup": json.dumps({
            "inline_keyboard": [[
                {"text": f"📋 Copy {username}", "callback_data": "none"} # Visual button
            ]]
        })
    }

    async with aiohttp.ClientSession() as s:
        url = f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto"
        async with s.post(url, data=payload) as r:
            return await r.json()

# --- 5. MAIN ENGINE ---
def on_message(ws, msg):
    data = json.loads(msg)
    t, d, op = data.get('t'), data.get('d'), data.get('op')

    if op == 10:
        threading.Thread(target=heartbeat, args=(ws, d['heartbeat_interval']/1000), daemon=True).start()

    if t == "READY":
        print(f"✅ LOGGED IN: {d['user']['username']}")
        guild_sync_info = {}
        for g in d.get('guilds', []):
            GUILD_NAMES[g['id']] = g.get('name', 'Unknown Server')
            guild_sync_info[g['id']] = [c['id'] for c in g.get('channels', [])[:3]]
        threading.Thread(target=hard_sync, args=(ws, guild_sync_info), daemon=True).start()

    if t in ["GUILD_MEMBER_ADD", "GUILD_MEMBER_LIST_UPDATE"]:
        u = None
        guild_id = d.get('guild_id')
        server_name = GUILD_NAMES.get(guild_id, "Unknown Server")
        
        if t == "GUILD_MEMBER_ADD":
            u = d.get('user', {})
        else:
            for op_item in d.get('ops', []):
                if op_item.get('op') == "INSERT":
                    u = op_item.get('item', {}).get('member', {}).get('user', {})
        
        if u and not u.get('bot'):
            user_key = f"{u['id']}_{guild_id}"
            if user_key not in JOIN_CACHE:
                JOIN_CACHE.append(user_key)
                timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
                
                # Putting username in <code> makes it tap-to-copy in Telegram
                caption = (f"<b>New Member Detection</b>\n\n"
                           f"👤 Username » <code>{html.escape(u['username'])}</code>\n"
                           f"🆔 ID » <code>{u['id']}</code>\n"
                           f"⏳ Joined At » {timestamp}\n"
                           f"🌍 Server » {html.escape(server_name)}")
                
                asyncio.run(send_tg_photo(caption, u['id'], u.get('avatar'), u['username']))

    if t == "MESSAGE_CREATE":
        content = d.get('content', '').lower()
        if any(k in content for k in KEYWORDS):
            u = d['author']
            server_name = GUILD_NAMES.get(d.get('guild_id'), "Unknown Server")
            caption = (f"🎯 <b>Keyword Match</b>\n\n"
                       f"👤 User » <code>{html.escape(u['username'])}</code>\n"
                       f"🆔 ID » <code>{u['id']}</code>\n"
                       f"💬 Msg » {html.escape(content[:200])}\n"
                       f"🌍 Server » {html.escape(server_name)}\n"
                       f"🔗 <a href='https://discord.com/channels/{d.get('guild_id')}/{d.get('channel_id')}/{d.get('id')}'>Link</a>")
            asyncio.run(send_tg_photo(caption, u['id'], u.get('avatar'), u['username']))

def hard_sync(ws, guild_sync_info):
    time.sleep(3)
    for g_id, channels in guild_sync_info.items():
        try:
            ws.send(json.dumps({"op": 14, "d": {"guild_id": g_id, "channels": {c_id: [[0, 99]] for c_id in channels}}}))
            ws.send(json.dumps({"op": 8, "d": {"guild_id": g_id, "query": "", "limit": 0}}))
            time.sleep(1.2)
        except: break
    print("📡 SYNC COMPLETE: Tap-to-copy enabled.")

def heartbeat(ws, interval):
    while True:
        time.sleep(interval)
        try: ws.send(json.dumps({"op": 1, "d": None}))
        except: break

def on_open(ws):
    ws.send(json.dumps({
        "op": 2,
        "d": {
            "token": USER_TOKEN,
            "intents": 32767,
            "properties": {"os": "Windows", "browser": "Chrome", "device": ""},
            "presence": {"status": "online", "afk": False}
        }
    }))

if __name__ == "__main__":
    keep_alive()
    while True:
        try:
            apply_proxy()
            ws = websocket.WebSocketApp("wss://gateway.discord.gg/?v=9&encoding=json", on_open=on_open, on_message=on_message)
            ws.run_forever()
        except: pass
        time.sleep(10)