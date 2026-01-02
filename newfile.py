# bot.py для Railway
import telebot
from datetime import datetime, timedelta
import json
import os
import time

TOKEN = "8593709675:AAHWKxzj8Z_Bfl8FeEW4Phlr5nSblJnSaks"
bot = telebot.TeleBot(TOKEN, parse_mode='HTML')
bot.remove_webhook()

# ==================== ФАЙЛЫ ХРАНЕНИЯ ====================
RULES_FILE = "rules.json"
WARNS_FILE = "warns.json"

# ==================== Загрузка правил ====================
if os.path.exists(RULES_FILE):
    with open(RULES_FILE, "r", encoding="utf-8") as f:
        RULES = json.load(f)
        RULES = {int(k): v for k, v in RULES.items()}
else:
    RULES = {}

def save_rules():
    try:
        with open(RULES_FILE, "w", encoding="utf-8") as f:
            json.dump(RULES, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Ошибка при сохранении правил:", e)

# ==================== Загрузка варнов ====================
if os.path.exists(WARNS_FILE):
    with open(WARNS_FILE, "r", encoding="utf-8") as f:
        WARNS = json.load(f)
        WARNS = {int(k): {int(uid): v for uid, v in udict.items()} for k, udict in WARNS.items()}
else:
    WARNS = {}

def save_warns():
    with open(WARNS_FILE, "w", encoding="utf-8") as f:
        json.dump(WARNS, f, ensure_ascii=False, indent=2)

# ==================== ПЕРЕМЕННЫЕ ====================
STICKER_LOCK = {}
WORD_FILTER = {
    "хуй","хуи","хуя","хуе","хуё","пизд","пiзд","еба","ебу","ёб","еби","ебл",
    "бля","бляд","сука","сучк","мраз","гандон","даун","дебил","мудак","шлюх",
    "проститут","чмо","урод","падла","мразь","твар","нахер","нахуй","похер"
}

ALLOWED_REASONS = {
    'мат':'мат','оскорбление':'оскорбление','флуд':'флуд','пиар':'пиар','реклама':'реклама'
}

# ==================== ФУНКЦИИ ====================
def is_chat_mod(user_id, chat_id):
    try:
        admins = bot.get_chat_administrators(chat_id)
        for a in admins:
            if a.user.id == user_id:
                return True
    except:
        pass
    return False

def parse_time(text):
    if not text or len(text) < 2: return None
    try: num = int(text[:-1])
    except: return None
    unit = text[-1].lower()
    if unit == 'm': return timedelta(minutes=num)
    if unit == 'h': return timedelta(hours=num)
    if unit == 'd': return timedelta(days=num)
    return None

def human_duration(text):
    if not text or len(text)<2: return text
    try: num=int(text[:-1])
    except: return text
    unit=text[-1].lower()
    if unit=='m': return f"{num} минут"
    if unit=='h':
        if 11<=num%100<=14: suf="часов"
        elif num%10==1: suf="час"
        elif 2<=num%10<=4: suf="часа"
        else: suf="часов"
        return f"{num} {suf}"
    if unit=='d':
        if num==1: return "1 день"
        return f"{num} дней"
    return text

def get_username_display(u):
    if getattr(u,"username",None): return f"@{u.username}"
    return f"id{u.id}"

def get_target_user(message):
    if message.reply_to_message: return message.reply_to_message.from_user
    parts = message.text.split()
    if len(parts)<2: return None
    user_text = parts[1]
    if user_text.isdigit():
        try: return bot.get_chat_member(message.chat.id,int(user_text)).user
        except: return None
    if user_text.startswith('@'):
        username=user_text[1:]
        try:
            for m in bot.get_chat_administrators(message.chat.id):
                if m.user.username and m.user.username.lower()==username.lower():
                    return m.user
        except: return None
    return None

# ==================== МУТЫ ====================
@bot.message_handler(commands=['mute'])
def cmd_mute(message):
    if not is_chat_mod(message.from_user.id,message.chat.id): return
    if not message.reply_to_message: return
    parts=message.text.split()
    duration_arg=parts[1] if len(parts)>=2 else "1h"
    reason_arg=parts[2].lower() if len(parts)>=3 else "не указана"
    td=parse_time(duration_arg) or timedelta(hours=1)
    until=datetime.utcnow()+td
    target=message.reply_to_message.from_user
    try:
        bot.restrict_chat_member(
            message.chat.id,target.id,until_date=int(until.timestamp()),
            can_send_messages=False,can_send_media_messages=False,
            can_send_other_messages=False,can_add_web_page_previews=False
        )
    except: return
    dur_readable=human_duration(duration_arg)
    reason=ALLOWED_REASONS.get(reason_arg,reason_arg)
    bot.send_message(message.chat.id,
                     f"Пользователь ({get_username_display(target)}) ограничен на {dur_readable}\nПричина: {reason}\nМодератор {get_username_display(message.from_user)}",
                     disable_web_page_preview=True)

@bot.message_handler(commands=['unmute'])
def cmd_unmute(message):
    if not is_chat_mod(message.from_user.id,message.chat.id): return
    if not message.reply_to_message: return
    target=message.reply_to_message.from_user
    try:
        bot.restrict_chat_member(
            message.chat.id,target.id,
            can_send_messages=True,can_send_media_messages=True,
            can_send_other_messages=True,can_add_web_page_previews=True
        )
    except: return

@bot.message_handler(commands=['ban'])
def cmd_ban(message):
    if not is_chat_mod(message.from_user.id,message.chat.id): return
    if not message.reply_to_message: return
    target=message.reply_to_message.from_user
    try:
        bot.ban_chat_member(message.chat.id,target.id)
    except: return

# ==================== АВТОФИЛЬТР ====================
@bot.message_handler(func=lambda m: True,content_types=['text','sticker'])
def auto_filter(message):
    chat_id=message.chat.id
    if message.content_type=='sticker':
        mode=STICKER_LOCK.get(chat_id,{"all":False,"users":set()})
        if mode["all"] or message.from_user.id in mode["users"]:
            try: bot.delete_message(chat_id,message.message_id)
            except: pass; return
    if message.content_type=='text':
        txt=message.text.lower()
        if any(w in txt for w in WORD_FILTER):
            try: bot.delete_message(chat_id,message.message_id)
            except: pass; return
    if message.text.startswith('+правила') and is_chat_mod(message.from_user.id,chat_id):
        text=message.text[len('+правила'):].strip()
        if text: RULES[chat_id]=text; save_rules(); bot.send_message(chat_id,"Правила обновлены"); return
    if message.text.lower() in ['правила','+правила?']:
        text=RULES.get(chat_id)
        bot.send_message(chat_id,f"Правила:\n{text}" if text else "Правила ещё не заданы"); return
    if message.text.startswith('+стикеры') and is_chat_mod(message.from_user.id,chat_id):
        parts=message.text.split()
        mode=STICKER_LOCK.get(chat_id,{"all":False,"users":set()})
        if len(parts)==1: mode["all"]=True
        elif len(parts)>=2 and message.reply_to_message: mode["users"].add(message.reply_to_message.from_user.id)
        STICKER_LOCK[chat_id]=mode; return
    if message.text.startswith('-стикеры') and is_chat_mod(message.from_user.id,chat_id):
        parts=message.text.split()
        mode=STICKER_LOCK.get(chat_id,{"all":False,"users":set()})
        if len(parts)==1: mode["all"]=False
        elif len(parts)>=2 and message.reply_to_message: mode["users"].discard(message.reply_to_message.from_user.id)
        STICKER_LOCK[chat_id]=mode; return

# ==================== ВАРНЫ ====================
def cleanup_warns():
    now=time.time(); changed=False
    for chat_id in list(WARNS.keys()):
        for user_id in list(WARNS[chat_id].keys()):
            WARNS[chat_id][user_id]=[w for w in WARNS[chat_id][user_id] if now-w['time']<30*24*3600]
            if not WARNS[chat_id][user_id]: del WARNS[chat_id][user_id]; changed=True
        if not WARNS[chat_id]: del WARNS[chat_id]; changed=True
    if changed: save_warns()

def add_warn(chat_id,user_id,reason,moderator_id):
    cleanup_warns()
    if chat_id not in WARNS: WARNS[chat_id]={}
    if user_id not in WARNS[chat_id]: WARNS[chat_id][user_id]=[]
    WARNS[chat_id][user_id].append({"reason":reason,"moderator":moderator_id,"time":time.time()})
    save_warns()
    return len(WARNS[chat_id][user_id])

def get_user_warns(chat_id,user_id):
    cleanup_warns()
    return WARNS.get(chat_id,{}).get(user_id,[])

@bot.message_handler(commands=['warn'])
def cmd_warn(message):
    if not is_chat_mod(message.from_user.id,message.chat.id): return
    target=get_target_user(message)
    if not target: return bot.send_message(message.chat.id,"Пользователь не найден.")
    parts=message.text.split(maxsplit=2)
    reason=parts[2] if len(parts)>2 else "не указана"
    total_warns=add_warn(message.chat.id,target.id,reason,message.from_user.id)
    bot.send_message(message.chat.id,f"⚠ Варн выдан {get_username_display(target)}\nПричина: {reason}\nВсего варнов: {total_warns}")
    if total_warns>=3:
        until=datetime.utcnow()+timedelta(days=40)
        try:
            bot.restrict_chat_member(message.chat.id,target.id,until_date=int(until.timestamp()),
                                     can_send_messages=False,can_send_media_messages=False,
                                     can_send_other_messages=False,can_add_web_page_previews=False)
            bot.send_message(message.chat.id,f"🚫 {get_username_display(target)} получил 3 варна и автоматически ограничен на 40 дней!")
        except: pass

@bot.message_handler(commands=['warns'])
def cmd_warns(message):
    target=get_target_user(message) if not message.reply_to_message else message.reply_to_message.from_user
    if not target: return bot.send_message(message.chat.id,"Пользователь не найден.")
    warns=get_user_warns(message.chat.id,target.id)
    if not warns: return bot.send_message(message.chat.id,f"У {get_username_display(target)} нет варнов.")
    text=f"⚠ Варны {get_username_display(target)}:\n"
    for i,w in enumerate(warns,1):
        time_str=datetime.utcfromtimestamp(w['time']).strftime("%Y-%m-%d")
        text+=f"{i}. Причина: {w['reason']}, Дата: {time_str}\n"
    bot.send_message(message.chat.id,text)

# ==================== ЗАПУСК ====================
if __name__ == '__main__':
    bot.polling(none_stop=True)