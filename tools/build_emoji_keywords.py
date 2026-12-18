#!/usr/bin/env python3
"""
Build ``emoji_keywords.json`` — the bilingual (EN/RU) keyword index used by
``emoji_search.py``.

Sources
-------
* `emojibase-data <https://github.com/milesj/emojibase>`_ (MIT) — CLDR based
  labels, tags and shortcodes for every emoji, in English and Russian.
* Curated slang, aliases and phrases in :data:`EXTRA_KEYWORDS` / :data:`PHRASES`
  below (living in this repository, MIT).

Usage
-----
    python tools/build_emoji_keywords.py                 # downloads emojibase-data
    python tools/build_emoji_keywords.py --source-dir /tmp/emojibase-package
    python tools/build_emoji_keywords.py --check          # verify file is fresh

The generated file is committed so the app has no runtime network dependency.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tarfile
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from emojis import EMOJI_DATA  # noqa: E402

EMOJIBASE_VERSION = "18.0.0"
EMOJIBASE_URL = (
    "https://registry.npmjs.org/emojibase-data/-/emojibase-data-{version}.tgz"
)
OUT_FILE = ROOT / "emoji_keywords.json"
LOCALES = ("en", "ru")
SHORTCODE_SETS = ("emojibase", "github")


# ---------------------------------------------------------------------------
# Curated additions: slang, internet-speak and common phrases.
# CLDR gives precise nouns ("улыбающееся лицо"); these add the words people
# actually type into a search box.
# ---------------------------------------------------------------------------

EXTRA_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "😀": {"en": ["grin", "grinning", "happy", "smile", "hey", "hello", "lol"],
           "ru": ["улыбка", "улыбочка", "радость", "счастье", "привет", "лол"]},
    "😃": {"en": ["happy", "joy", "excited", "yay"], "ru": ["радость", "восторг", "ура"]},
    "😄": {"en": ["happy", "smile", "cheerful"], "ru": ["улыбка", "весело", "смех"]},
    "😁": {"en": ["grin", "teeth", "proud"], "ru": ["ухмылка", "зубы", "довольный"]},
    "😆": {"en": ["laugh", "laughing", "haha", "xd"], "ru": ["смех", "хаха", "ржу", "кек"]},
    "😅": {"en": ["sweat", "nervous", "phew", "awkward"],
           "ru": ["пот", "нервный смех", "неловко", "фух"]},
    "🤣": {"en": ["rofl", "lmao", "lol", "crying laughing", "haha"],
           "ru": ["ржунимагу", "лол", "кек", "ору", "ржака", "ахаха"]},
    "😂": {"en": ["joy", "lol", "lmao", "tears of joy", "haha", "funny"],
           "ru": ["слёзы радости", "лол", "ржу", "ору", "смешно", "ахаха"]},
    "🙂": {"en": ["smile", "fine", "okay", "polite"], "ru": ["улыбка", "норм", "ок", "вежливо"]},
    "🙃": {"en": ["upside down", "sarcasm", "irony", "silly"],
           "ru": ["перевёрнутый", "сарказм", "ирония"]},
    "😉": {"en": ["wink", "flirt", "joke", "winking"], "ru": ["подмигивание", "флирт", "шутка"]},
    "😊": {"en": ["blush", "shy", "warm", "thank you"], "ru": ["румянец", "стесняюсь", "спасибо"]},
    "😇": {"en": ["angel", "innocent", "halo", "good"], "ru": ["ангел", "невинный", "святой"]},
    "🥰": {"en": ["love", "adore", "hearts", "crush", "in love"],
           "ru": ["любовь", "влюблён", "обожаю", "милота", "краш"]},
    "😍": {"en": ["love", "heart eyes", "adore", "crush", "beautiful"],
           "ru": ["влюблён", "сердечки в глазах", "обожаю", "краш", "красиво"]},
    "🤩": {"en": ["star struck", "wow", "amazed", "mind blown"],
           "ru": ["вау", "восторг", "звёзды", "потрясающе"]},
    "😘": {"en": ["kiss", "kissing", "love you", "muah"], "ru": ["поцелуй", "чмок", "люблю"]},
    "😋": {"en": ["yummy", "tasty", "delicious", "food"], "ru": ["вкусно", "ням", "объедение"]},
    "😛": {"en": ["tongue", "silly", "tease"], "ru": ["язык", "дразнюсь"]},
    "😜": {"en": ["wink", "tongue", "crazy", "joke"], "ru": ["подмигиваю", "язык", "шутка"]},
    "🤪": {"en": ["crazy", "zany", "wild", "silly"], "ru": ["сумасшедший", "ку-ку", "безумный"]},
    "🤑": {"en": ["money", "rich", "cash", "dollar"], "ru": ["деньги", "богатый", "бабки"]},
    "🤗": {"en": ["hug", "hugging", "warm", "welcome"], "ru": ["обнимаю", "обнимашки", "объятия"]},
    "🤭": {"en": ["oops", "giggle", "shy"], "ru": ["ой", "хихикаю", "смущение"]},
    "🤫": {"en": ["quiet", "shush", "secret", "silence"], "ru": ["тихо", "тсс", "секрет"]},
    "🤔": {"en": ["thinking", "hmm", "wonder", "maybe", "idk"],
           "ru": ["думаю", "хм", "размышляю", "не знаю"]},
    "🫡": {"en": ["salute", "yes sir", "respect", "ok"], "ru": ["салют", "есть", "уважение"]},
    "🤨": {"en": ["skeptical", "suspicious", "really", "huh"],
           "ru": ["скепсис", "подозрение", "серьёзно", "что"]},
    "😐": {"en": ["neutral", "meh", "whatever", "blank"], "ru": ["нейтрально", "пофиг", "мда"]},
    "🙄": {"en": ["eye roll", "whatever", "annoyed", "duh"],
           "ru": ["закатить глаза", "ну да конечно", "бесит"]},
    "😬": {"en": ["awkward", "grimace", "yikes", "oops"], "ru": ["неловко", "ой", "гримаса"]},
    "😌": {"en": ["relieved", "calm", "peaceful", "zen"], "ru": ["облегчение", "спокойствие", "дзен"]},
    "😴": {"en": ["sleep", "sleeping", "tired", "zzz", "bedtime"],
           "ru": ["спать", "сон", "устал", "баиньки", "спокойной ночи"]},
    "😷": {"en": ["mask", "sick", "covid", "ill"], "ru": ["маска", "болею", "болезнь"]},
    "🤒": {"en": ["sick", "fever", "ill", "temperature"], "ru": ["болею", "температура", "жар"]},
    "🤯": {"en": ["mind blown", "exploding head", "wow", "shocked"],
           "ru": ["взрыв мозга", "шок", "вау", "крыша едет"]},
    "🥳": {"en": ["party", "celebrate", "birthday", "yay", "hooray"],
           "ru": ["вечеринка", "праздник", "день рождения", "ура"]},
    "🥸": {"en": ["incognito", "disguise", "spy", "fake"], "ru": ["инкогнито", "маскировка", "шпион"]},
    "😎": {"en": ["cool", "sunglasses", "chill", "swag", "boss"],
           "ru": ["крутой", "очки", "пофиг", "чилл", "стильно"]},
    "🤓": {"en": ["nerd", "geek", "smart", "study"], "ru": ["ботан", "умный", "задрот", "учёба"]},
    "🥺": {"en": ["please", "puppy eyes", "begging", "cute"],
           "ru": ["пожалуйста", "умоляю", "мило", "прошу"]},
    "😭": {"en": ["cry", "crying", "sob", "tears", "sad", "sobbing"],
           "ru": ["плачу", "слёзы", "рыдаю", "грустно", "рыдание"]},
    "😡": {"en": ["angry", "mad", "rage", "annoyed"], "ru": ["злой", "злость", "бесит", "ярость"]},
    "🤬": {"en": ["cursing", "swearing", "furious", "wtf"],
           "ru": ["мат", "ругань", "бесит", "ярость"]},
    "😈": {"en": ["devil", "evil", "mischief", "naughty"], "ru": ["дьявол", "чёрт", "хитро", "зло"]},
    "💀": {"en": ["skull", "dead", "dying", "dead laughing", "lol"],
           "ru": ["череп", "умер", "скибиди", "ржу", "кринж"]},
    "💩": {"en": ["poop", "shit", "crap", "bad"], "ru": ["какашка", "говно", "полный отстой"]},
    "🤡": {"en": ["clown", "joke", "fool", "cringe"], "ru": ["клоун", "шут", "кринж", "позор"]},
    "👻": {"en": ["ghost", "boo", "halloween", "spooky"], "ru": ["призрак", "бу", "хэллоуин"]},
    "👽": {"en": ["alien", "ufo", "space", "weird"], "ru": ["пришелец", "нло", "космос", "чужой"]},
    "🤖": {"en": ["robot", "bot", "ai", "machine"], "ru": ["робот", "бот", "ии", "машина"]},
    "❤️": {"en": ["heart", "love", "red heart", "like", "love you"],
           "ru": ["сердце", "сердечко", "любовь", "люблю", "нравится"]},
    "🧡": {"en": ["orange heart", "love"], "ru": ["оранжевое сердце", "любовь"]},
    "💛": {"en": ["yellow heart", "friend", "love"], "ru": ["жёлтое сердце", "друг", "любовь"]},
    "💚": {"en": ["green heart", "nature", "love"], "ru": ["зелёное сердце", "природа", "любовь"]},
    "💙": {"en": ["blue heart", "love"], "ru": ["синее сердце", "любовь"]},
    "💜": {"en": ["purple heart", "love", "bts"], "ru": ["фиолетовое сердце", "любовь"]},
    "🖤": {"en": ["black heart", "dark", "love"], "ru": ["чёрное сердце", "любовь"]},
    "🤍": {"en": ["white heart", "love", "pure"], "ru": ["белое сердце", "любовь"]},
    "💔": {"en": ["broken heart", "heartbreak", "sad", "breakup"],
           "ru": ["разбитое сердце", "расставание", "грустно", "боль"]},
    "💖": {"en": ["sparkling heart", "love", "crush"], "ru": ["блестящее сердце", "любовь"]},
    "💘": {"en": ["cupid", "love", "valentine"], "ru": ["стрела амура", "любовь", "валентинка"]},
    "💯": {"en": ["hundred", "perfect", "100", "score"], "ru": ["сто", "идеально", "точно", "пять"]},
    "👋": {"en": ["wave", "hello", "hi", "bye", "hey", "goodbye"],
           "ru": ["привет", "пока", "машу", "здравствуй", "до свидания"]},
    "🤚": {"en": ["hand", "stop"], "ru": ["рука", "стоп"]},
    "✋": {"en": ["hand", "stop", "high five"], "ru": ["рука", "стоп", "дай пять"]},
    "🖖": {"en": ["vulcan", "spock", "trek"], "ru": ["вулканский салют", "спок"]},
    "👌": {"en": ["ok", "okay", "perfect", "nice", "sure"],
           "ru": ["ок", "окей", "отлично", "норм", "класс"]},
    "✌️": {"en": ["peace", "victory", "two"], "ru": ["мир", "победа", "виктория"]},
    "🤞": {"en": ["fingers crossed", "luck", "hope"], "ru": ["скрестил пальцы", "удача", "надеюсь"]},
    "🤟": {"en": ["love you", "rock"], "ru": ["люблю", "рок"]},
    "🤘": {"en": ["rock", "metal", "horns"], "ru": ["рок", "метал", "козa"]},
    "👍": {"en": ["thumbs up", "like", "ok", "yes", "good", "approve", "nice"],
           "ru": ["палец вверх", "лайк", "класс", "хорошо", "согласен", "молодец", "плюс"]},
    "👎": {"en": ["thumbs down", "dislike", "no", "bad", "nope"],
           "ru": ["палец вниз", "дизлайк", "плохо", "нет", "минус"]},
    "✊": {"en": ["fist", "power", "solidarity"], "ru": ["кулак", "сила", "солидарность"]},
    "👊": {"en": ["fist bump", "punch", "bro"], "ru": ["кулачок", "бро", "удар"]},
    "👏": {"en": ["clap", "applause", "bravo", "well done"],
           "ru": ["хлопаю", "аплодисменты", "браво", "молодец"]},
    "🙌": {"en": ["raise hands", "hooray", "celebrate", "yay"],
           "ru": ["ура", "праздную", "руки вверх", "класс"]},
    "🫶": {"en": ["heart hands", "love", "gratitude"], "ru": ["сердце руками", "любовь", "спасибо"]},
    "🤝": {"en": ["handshake", "deal", "agreement"], "ru": ["рукопожатие", "договорились", "сделка"]},
    "🙏": {"en": ["pray", "please", "thanks", "thank you", "namaste"],
           "ru": ["спасибо", "пожалуйста", "молитва", "благодарю"]},
    "✍️": {"en": ["writing", "sign", "note"], "ru": ["пишу", "подпись", "заметка"]},
    "💪": {"en": ["muscle", "strong", "gym", "power", "flex"],
           "ru": ["мышца", "сила", "качалка", "мощь"]},
    "🧠": {"en": ["brain", "smart", "mind", "think"], "ru": ["мозг", "ум", "думаю"]},
    "👀": {"en": ["eyes", "look", "watching", "see", "stalker"],
           "ru": ["глаза", "смотрю", "вижу", "слежу"]},
    "🫦": {"en": ["bite lip", "flirt"], "ru": ["кусаю губу", "флирт"]},
    "💋": {"en": ["kiss mark", "kiss", "lips"], "ru": ["поцелуй", "губы"]},
    "🔥": {"en": ["fire", "lit", "hot", "awesome", "cool", "top", "burn"],
           "ru": ["огонь", "топ", "круто", "жарко", "пушка", "шедевр"]},
    "✨": {"en": ["sparkles", "shiny", "magic", "new", "beautiful"],
           "ru": ["искры", "блеск", "магия", "красиво", "новое"]},
    "⭐": {"en": ["star", "favorite", "best", "rating"], "ru": ["звезда", "избранное", "лучший", "рейтинг"]},
    "🌟": {"en": ["glowing star", "special", "great"], "ru": ["сияющая звезда", "особенный", "супер"]},
    "💫": {"en": ["dizzy", "star", "sparkle"], "ru": ["головокружение", "звёздочки"]},
    "⚡": {"en": ["lightning", "fast", "power", "energy", "zap"],
           "ru": ["молния", "быстро", "энергия", "ток"]},
    "💥": {"en": ["boom", "explosion", "collision", "crash"], "ru": ["бум", "взрыв", "бах"]},
    "💦": {"en": ["sweat", "water", "splash"], "ru": ["капли", "вода", "брызги"]},
    "💨": {"en": ["dash", "fast", "wind", "run"], "ru": ["быстро", "ветер", "умчался"]},
    "💤": {"en": ["sleep", "zzz", "tired"], "ru": ["сон", "устал", "сплю"]},
    "🌈": {"en": ["rainbow", "pride", "colorful", "lgbt"], "ru": ["радуга", "цвета", "прайд"]},
    "☀️": {"en": ["sun", "sunny", "summer", "good morning", "day"],
           "ru": ["солнце", "солнечно", "лето", "доброе утро", "день"]},
    "🌙": {"en": ["moon", "night", "good night", "sleep"], "ru": ["луна", "ночь", "спокойной ночи"]},
    "🌧️": {"en": ["rain", "rainy", "weather", "gloomy"], "ru": ["дождь", "дождливо", "погода", "грустно"]},
    "❄️": {"en": ["snow", "winter", "cold", "freeze"], "ru": ["снег", "зима", "холод", "мороз"]},
    "🌊": {"en": ["wave", "sea", "ocean", "water"], "ru": ["волна", "море", "океан", "вода"]},
    "🌹": {"en": ["rose", "flower", "love", "romance"], "ru": ["роза", "цветок", "любовь", "романтика"]},
    "🌸": {"en": ["cherry blossom", "sakura", "spring", "cute"],
           "ru": ["сакура", "цветок", "весна", "мило"]},
    "🌻": {"en": ["sunflower", "summer", "flower"], "ru": ["подсолнух", "лето", "цветок"]},
    "🍀": {"en": ["clover", "luck", "lucky", "fortune"], "ru": ["клевер", "удача", "везение"]},
    "🎉": {"en": ["party", "celebrate", "congrats", "hooray", "yay", "birthday"],
           "ru": ["праздник", "ура", "поздравляю", "день рождения", "вечеринка"]},
    "🎊": {"en": ["confetti", "party", "celebrate"], "ru": ["конфетти", "праздник", "ура"]},
    "🎁": {"en": ["gift", "present", "birthday", "surprise"], "ru": ["подарок", "сюрприз", "день рождения"]},
    "🎂": {"en": ["cake", "birthday", "happy birthday", "party"],
           "ru": ["торт", "день рождения", "с днём рождения", "праздник"]},
    "🍰": {"en": ["cake", "dessert", "sweet"], "ru": ["торт", "десерт", "сладкое"]},
    "🏆": {"en": ["trophy", "win", "winner", "champion", "best"],
           "ru": ["трофей", "победа", "чемпион", "лучший", "первое место"]},
    "🎯": {"en": ["target", "goal", "bullseye", "aim"], "ru": ["цель", "в точку", "мишень"]},
    "🎮": {"en": ["game", "gaming", "controller", "play"], "ru": ["игра", "геймпад", "играть"]},
    "⚽": {"en": ["soccer", "football", "ball", "sport"], "ru": ["футбол", "мяч", "спорт"]},
    "🏀": {"en": ["basketball", "ball", "sport"], "ru": ["баскетбол", "мяч", "спорт"]},
    "🎵": {"en": ["music", "note", "song", "sound"], "ru": ["музыка", "нота", "песня", "звук"]},
    "🎶": {"en": ["music", "notes", "song", "melody"], "ru": ["музыка", "ноты", "мелодия"]},
    "🎤": {"en": ["microphone", "sing", "karaoke", "mic"], "ru": ["микрофон", "петь", "караоке"]},
    "📷": {"en": ["camera", "photo", "picture"], "ru": ["камера", "фото", "снимок"]},
    "💻": {"en": ["laptop", "computer", "work", "code", "dev"],
           "ru": ["ноутбук", "компьютер", "работа", "код"]},
    "📱": {"en": ["phone", "mobile", "smartphone", "call"], "ru": ["телефон", "смартфон", "мобилка"]},
    "✈️": {"en": ["airplane", "flight", "travel", "trip", "vacation"],
           "ru": ["самолёт", "полёт", "путешествие", "отпуск"]},
    "🚗": {"en": ["car", "auto", "drive"], "ru": ["машина", "авто", "тачка", "ехать"]},
    "🏠": {"en": ["house", "home", "family"], "ru": ["дом", "жильё", "семья"]},
    "🔑": {"en": ["key", "access", "unlock"], "ru": ["ключ", "доступ", "открыть"]},
    "🔒": {"en": ["lock", "locked", "secure", "private"], "ru": ["замок", "закрыто", "приватно"]},
    "✅": {"en": ["check", "yes", "done", "ok", "correct", "approved"],
           "ru": ["галочка", "да", "готово", "верно", "согласен"]},
    "❌": {"en": ["cross", "no", "wrong", "cancel", "nope"],
           "ru": ["крест", "нет", "неверно", "отмена"]},
    "❓": {"en": ["question", "what", "help"], "ru": ["вопрос", "что", "помогите"]},
    "❗": {"en": ["exclamation", "important", "attention"], "ru": ["восклицание", "важно", "внимание"]},
    "💡": {"en": ["idea", "bulb", "insight", "tip"], "ru": ["идея", "лампочка", "мысль", "совет"]},
    "🔔": {"en": ["bell", "notification", "reminder", "alert"], "ru": ["колокол", "уведомление", "напоминание"]},
    "📌": {"en": ["pin", "important", "note"], "ru": ["кнопка", "важно", "заметка"]},
    "💬": {"en": ["speech", "chat", "message", "talk"], "ru": ["сообщение", "чат", "разговор"]},
    "📝": {"en": ["memo", "note", "write", "todo"], "ru": ["заметка", "пишу", "список дел"]},
    "📅": {"en": ["calendar", "date", "schedule"], "ru": ["календарь", "дата", "расписание"]},
    "⏰": {"en": ["alarm", "time", "clock", "deadline"], "ru": ["будильник", "время", "дедлайн"]},
    "🚀": {"en": ["rocket", "launch", "fast", "startup", "go"],
           "ru": ["ракета", "запуск", "старт", "быстро", "погнали"]},
    "🍕": {"en": ["pizza", "food", "italian"], "ru": ["пицца", "еда", "вкусно"]},
    "🍔": {"en": ["burger", "fastfood", "food"], "ru": ["бургер", "фастфуд", "еда"]},
    "🍺": {"en": ["beer", "drink", "party", "pub"], "ru": ["пиво", "выпить", "бар"]},
    "🍷": {"en": ["wine", "drink", "romantic"], "ru": ["вино", "выпить", "романтика"]},
    "☕": {"en": ["coffee", "morning", "cafe", "espresso"], "ru": ["кофе", "утро", "кафе"]},
    "🍵": {"en": ["tea", "green tea", "calm"], "ru": ["чай", "зелёный чай", "спокойствие"]},
    "🍎": {"en": ["apple", "fruit", "healthy"], "ru": ["яблоко", "фрукт", "здоровье"]},
    "🐶": {"en": ["dog", "puppy", "pet"], "ru": ["собака", "пёс", "щенок", "питомец"]},
    "🐱": {"en": ["cat", "kitten", "pet"], "ru": ["кошка", "кот", "котёнок", "питомец"]},
    "🐻": {"en": ["bear", "teddy"], "ru": ["медведь", "мишка"]},
    "🦊": {"en": ["fox", "cunning"], "ru": ["лиса", "хитрый"]},
    "🐸": {"en": ["frog", "pepe"], "ru": ["лягушка", "жаба"]},
    "🦋": {"en": ["butterfly", "change", "nature"], "ru": ["бабочка", "природа"]},
    "🐾": {"en": ["paw", "pet", "animal"], "ru": ["лапы", "питомец", "животное"]},
    "🇷🇺": {"en": ["russia", "russian", "moscow", "flag"], "ru": ["россия", "русский", "москва", "флаг"]},
    "🇺🇸": {"en": ["usa", "america", "flag"], "ru": ["сша", "америка", "флаг"]},
    "🇬🇧": {"en": ["uk", "britain", "england", "flag"], "ru": ["великобритания", "англия", "флаг"]},
    "🇩🇪": {"en": ["germany", "german", "flag"], "ru": ["германия", "немецкий", "флаг"]},
    "🇫🇷": {"en": ["france", "french", "flag"], "ru": ["франция", "французский", "флаг"]},
    "🇯🇵": {"en": ["japan", "japanese", "flag"], "ru": ["япония", "японский", "флаг"]},
    "🇨🇳": {"en": ["china", "chinese", "flag"], "ru": ["китай", "китайский", "флаг"]},
    "🇰🇷": {"en": ["korea", "korean", "flag"], "ru": ["корея", "корейский", "флаг"]},
    "🇺🇦": {"en": ["ukraine", "ukrainian", "flag"], "ru": ["украина", "украинский", "флаг"]},
    "🇧🇾": {"en": ["belarus", "flag"], "ru": ["беларусь", "белоруссия", "флаг"]},
    "🇰🇿": {"en": ["kazakhstan", "flag"], "ru": ["казахстан", "флаг"]},
    "🇮🇹": {"en": ["italy", "italian", "flag"], "ru": ["италия", "итальянский", "флаг"]},
    "🇪🇸": {"en": ["spain", "spanish", "flag"], "ru": ["испания", "испанский", "флаг"]},
    "🇧🇷": {"en": ["brazil", "flag"], "ru": ["бразилия", "флаг"]},
    "🇹🇷": {"en": ["turkey", "turkish", "flag"], "ru": ["турция", "турецкий", "флаг"]},
    "🇵🇱": {"en": ["poland", "polish", "flag"], "ru": ["польша", "польский", "флаг"]},
    "🇮🇳": {"en": ["india", "indian", "flag"], "ru": ["индия", "индийский", "флаг"]},
    "🇦🇲": {"en": ["armenia", "flag"], "ru": ["армения", "флаг"]},
    "🇬🇪": {"en": ["georgia", "flag"], "ru": ["грузия", "флаг"]},
    "🇦🇿": {"en": ["azerbaijan", "flag"], "ru": ["азербайджан", "флаг"]},
    "🇺🇿": {"en": ["uzbekistan", "flag"], "ru": ["узбекистан", "флаг"]},
    "🇰🇬": {"en": ["kyrgyzstan", "flag"], "ru": ["киргизия", "кыргызстан", "флаг"]},
    "🇲🇩": {"en": ["moldova", "flag"], "ru": ["молдова", "флаг"]},
    "🇱🇻": {"en": ["latvia", "flag"], "ru": ["латвия", "флаг"]},
    "🇱🇹": {"en": ["lithuania", "flag"], "ru": ["литва", "флаг"]},
    "🇪🇪": {"en": ["estonia", "flag"], "ru": ["эстония", "флаг"]},
    "🇫🇮": {"en": ["finland", "flag"], "ru": ["финляндия", "флаг"]},
    "🇸🇪": {"en": ["sweden", "flag"], "ru": ["швеция", "флаг"]},
    "🇳🇴": {"en": ["norway", "flag"], "ru": ["норвегия", "флаг"]},
    "🇨🇦": {"en": ["canada", "flag"], "ru": ["канада", "флаг"]},
    "🇦🇺": {"en": ["australia", "flag"], "ru": ["австралия", "флаг"]},
    "🇮🇱": {"en": ["israel", "flag"], "ru": ["израиль", "флаг"]},
    "🇪🇬": {"en": ["egypt", "flag"], "ru": ["египет", "флаг"]},
    "🏳️‍🌈": {"en": ["rainbow flag", "pride", "lgbt"], "ru": ["радужный флаг", "прайд"]},
    "🕐": {"en": ["clock", "time", "recent"], "ru": ["часы", "время", "недавние"]},
    "💔": {"en": ["breakup", "heartbreak"], "ru": ["расставание", "разбитое сердце"]},
    "😢": {"en": ["sad", "tear", "cry"], "ru": ["грустно", "плачу", "слеза"]},
    "😞": {"en": ["disappointed", "sad", "letdown"], "ru": ["разочарован", "грустно", "обидно"]},
    "😱": {"en": ["scream", "shock", "scared", "omg"], "ru": ["крик", "шок", "страх", "омг"]},
    "🥶": {"en": ["cold", "freezing", "winter"], "ru": ["холодно", "замёрз", "зима"]},
    "🥵": {"en": ["hot", "heat", "sweating"], "ru": ["жарко", "пекло", "пот"]},
    "🤢": {"en": ["nausea", "sick", "gross"], "ru": ["тошнит", "противно", "фу"]},
    "🫠": {"en": ["melting", "embarrassed", "dying"], "ru": ["плавится", "неловко", "умираю"]},
    "🫡": {"en": ["salute", "respect", "roger"], "ru": ["салют", "есть", "уважение"]},
    "🫣": {"en": ["peeking", "scared", "shy"], "ru": ["подглядываю", "боюсь", "стесняюсь"]},
    "🫤": {"en": ["confused", "meh", "unsure"], "ru": ["неуверен", "непонятно", "мда"]},
    "😶‍🌫️": {"en": ["speechless", "fog", "confused"], "ru": ["без слов", "туман", "непонятно"]},
    "🤷": {"en": ["shrug", "dunno", "idk", "whatever", "no idea"],
           "ru": ["не знаю", "пожимаю плечами", "пофиг", "без понятия"]},
    "🤦": {"en": ["facepalm", "oops", "stupid", "ugh"], "ru": ["фейспалм", "рукалицо", "ну дурак"]},
    "😤": {"en": ["determined", "proud", "annoyed"], "ru": ["решимость", "гордость", "злюсь"]},
    "💐": {"en": ["bouquet", "flowers", "congrats"], "ru": ["букет", "цветы", "поздравляю"]},
    "🎓": {"en": ["graduation", "study", "school", "university"], "ru": ["выпускной", "учёба", "университет"]},
    "📚": {"en": ["books", "study", "library", "read"], "ru": ["книги", "учёба", "читать"]},
    "💼": {"en": ["work", "job", "business", "office"], "ru": ["работа", "бизнес", "офис"]},
    "🛒": {"en": ["shop", "cart", "buy", "groceries"], "ru": ["магазин", "корзина", "покупки"]},
    "💰": {"en": ["money", "bag", "salary", "rich"], "ru": ["деньги", "зарплата", "богатство"]},
    "💳": {"en": ["card", "pay", "credit"], "ru": ["карта", "оплата", "платёж"]},
    "🧹": {"en": ["clean", "broom", "tidy"], "ru": ["уборка", "метла", "чистота"]},
    "🛠️": {"en": ["tools", "fix", "repair"], "ru": ["инструменты", "починка", "ремонт"]},
    "🧪": {"en": ["test", "science", "lab", "experiment"], "ru": ["тест", "наука", "лаборатория"]},
    "🚧": {"en": ["construction", "wip", "work in progress"], "ru": ["стройка", "в работе", "недоделано"]},
    "⚙️": {"en": ["settings", "gear", "config"], "ru": ["настройки", "шестерёнка", "конфиг"]},
    "🔍": {"en": ["search", "find", "lookup", "zoom"], "ru": ["поиск", "найти", "искать"]},
    "🧲": {"en": ["magnet", "attract"], "ru": ["магнит", "притягивает"]},
    "🪄": {"en": ["magic", "wand", "fix"], "ru": ["магия", "волшебная палочка"]},
}

# phrase -> emojis. Phrases are indexed in the language they are written in.
PHRASES: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("доброе утро", "с добрым утром", "утро доброе", "good morning", "morning"),
     ("☀️", "🌅", "☕")),
    (("спокойной ночи", "доброй ночи", "good night", "goodnight"), ("🌙", "😴", "🛏️")),
    (("люблю тебя", "i love you", "love you", "люблю"), ("❤️", "😍", "🥰", "💖")),
    (("с днём рождения", "с днем рождения", "happy birthday", "днюха"),
     ("🎂", "🎉", "🎁", "🥳")),
    (("спасибо", "благодарю", "thank you", "thanks", "thx"), ("🙏", "😊", "🫶")),
    (("пожалуйста", "please", "pls"), ("🙏", "🥺")),
    (("поздравляю", "congratulations", "congrats", "grats"), ("🎉", "🎊", "🥳", "🏆")),
    (("привет", "здравствуйте", "хай", "hello", "hi", "hey"), ("👋", "😀", "🙋")),
    (("пока", "до свидания", "bye", "goodbye", "see you"), ("👋", "🫡")),
    (("как дела", "how are you", "hows it going"), ("🤔", "😊", "👋")),
    (("хорошего дня", "have a nice day"), ("☀️", "😊", "🌈")),
    (("удачи", "good luck"), ("🍀", "🤞", "✨")),
    (("согласен", "agree", "agreed", "одобряю"), ("👍", "✅", "🤝")),
    (("не согласен", "disagree", "против"), ("👎", "❌")),
    (("молодец", "well done", "good job", "браво"), ("👏", "👍", "🏆")),
    (("круто", "cool", "awesome", "great", "супер", "класс", "nice work"),
     ("🔥", "😎", "⭐", "💯")),
    (("смешно", "funny", "смех", "хаха", "haha", "лол", "lol", "ржака"),
     ("😂", "🤣", "😆")),
    (("кринж", "cringe"), ("🤡", "💀", "😬")),
    (("грустно", "sad", "печаль"), ("😢", "😞", "💔")),
    (("плачу", "crying", "рыдаю"), ("😭", "😢")),
    (("злюсь", "angry", "бесит", "ярость"), ("😡", "🤬", "😤")),
    (("думаю", "thinking", "hmm", "размышляю"), ("🤔", "💭", "🧠")),
    (("не знаю", "dunno", "idk", "без понятия"), ("🤷", "🤔")),
    (("устал", "tired", "вымотан"), ("😴", "🥱", "💤")),
    (("болею", "sick", "нездоров"), ("🤒", "😷", "🤧")),
    (("тороплюсь", "in a hurry", "быстро"), ("💨", "⚡", "🏃")),
    (("погнали", "let's go", "lets go", "поехали", "погнали!"), ("🚀", "🔥", "🏁")),
    (("готово", "done", "сделано", "finished"), ("✅", "👍", "🎉")),
    (("вопрос", "question", "help"), ("❓", "🤔")),
    (("внимание", "attention", "важно", "important"), ("❗", "📌", "🔔")),
    (("идея", "idea", "мысль"), ("💡", "🧠", "✨")),
    (("встреча", "meeting", "созвон"), ("📅", "💼", "🤝")),
    (("дедлайн", "deadline", "срочно", "asap"), ("⏰", "🔥", "🚧")),
    (("отпуск", "vacation", "holiday", "каникулы"), ("✈️", "🏖️", "🌴")),
    (("путешествие", "travel", "trip", "поездка"), ("✈️", "🧳", "🗺️")),
    (("дом", "home", "house", "домик"), ("🏠", "🏡")),
    (("работа", "work", "job", "офис", "office"), ("💼", "💻", "🏢")),
    (("учёба", "учеба", "study", "школа", "school"), ("📚", "🎓", "✍️")),
    (("деньги", "money", "зарплата", "salary"), ("💰", "💵", "🤑")),
    (("еда", "food", "поесть", "голоден", "hungry"), ("🍔", "🍕", "🍽️")),
    (("кофе", "coffee", "кофе break"), ("☕", "🥐")),
    (("пиво", "beer", "пивко"), ("🍺", "🍻")),
    (("вино", "wine", "бокал"), ("🍷", "🥂")),
    (("праздник", "party", "вечеринка", "тусовка"), ("🎉", "🥳", "🎊")),
    (("торт", "cake", "десерт", "dessert"), ("🎂", "🍰", "🧁")),
    (("музыка", "music", "song", "песня"), ("🎵", "🎶", "🎧")),
    (("игра", "game", "gaming", "поиграть"), ("🎮", "🕹️", "🎯")),
    (("спорт", "sport", "тренировка", "workout", "gym"), ("🏋️", "⚽", "💪")),
    (("футбол", "football", "soccer"), ("⚽", "🏟️")),
    (("погода", "weather"), ("🌤️", "🌧️", "🌈")),
    (("дождь", "rain", "дождливо"), ("🌧️", "☔", "💧")),
    (("снег", "snow", "зима", "winter"), ("❄️", "☃️", "🌨️")),
    (("солнце", "sun", "sunny", "жарко"), ("☀️", "🌞", "🌻")),
    (("ночь", "night", "вечер"), ("🌙", "🌃", "😴")),
    (("звезда", "star", "звёзды"), ("⭐", "🌟", "✨")),
    (("огонь", "fire", "топ", "hot"), ("🔥", "🚒")),
    (("сердце", "heart", "сердечко", "love"), ("❤️", "💖", "🫶")),
    (("поцелуй", "kiss", "чмок"), ("😘", "💋", "😚")),
    (("обнимаю", "hug", "обнимашки"), ("🤗", "🫂")),
    (("подмигиваю", "wink"), ("😉", "😜")),
    (("танцую", "dance", "dancing", "танцы"), ("💃", "🕺", "🎶")),
    (("пою", "sing", "singing", "караоке"), ("🎤", "🎶", "🎙️")),
    (("сплю", "sleep", "sleeping", "баиньки"), ("😴", "💤", "🛏️")),
    (("рассвет", "sunrise", "восход"), ("🌅", "🌄")),
    (("закат", "sunset", "закатик"), ("🌇", "🌆")),
    (("море", "sea", "ocean", "пляж", "beach"), ("🌊", "🏖️", "🌴")),
    (("кот", "cat", "котик", "кошка", "киса"), ("🐱", "🐈", "😺")),
    (("собака", "dog", "пёс", "пес", "собачка"), ("🐶", "🐕", "🐾")),
    (("медведь", "bear", "мишка"), ("🐻", "🧸")),
    (("пицца", "pizza"), ("🍕",)),
    (("бургер", "burger", "фастфуд"), ("🍔", "🍟")),
    (("суши", "sushi", "роллы"), ("🍣", "🍱")),
    (("яблоко", "apple"), ("🍎", "🍏")),
    (("цветы", "flowers", "букет"), ("💐", "🌹", "🌸")),
    (("подарок", "gift", "present"), ("🎁", "🎀")),
    (("победа", "win", "victory", "выиграл"), ("🏆", "🏅", "🥇")),
    (("первое место", "first place", "чемпион", "champion"), ("🥇", "🏆")),
    (("программирование", "programming", "code", "код", "разработка"), ("💻", "👨‍💻", "🧑‍💻")),
    (("баг", "bug", "ошибка", "error"), ("🐛", "❌", "🚧")),
    (("фикс", "fix", "починил", "fixed"), ("🛠️", "✅", "🔧")),
    (("релиз", "release", "деплой", "deploy", "ship it"), ("🚀", "📦", "🎉")),
    (("тест", "test", "тесты", "тестирование"), ("🧪", "✅", "🔍")),
    (("документация", "documentation", "docs", "доки"), ("📚", "📝", "📄")),
    (("настройки", "settings", "config", "конфиг"), ("⚙️", "🛠️")),
    (("поиск", "search", "найти", "искать"), ("🔍", "🕵️")),
    (("секрет", "secret", "тайна"), ("🤫", "🔒", "🕵️")),
    (("тишина", "silence", "quiet", "тсс"), ("🤫", "🔇")),
    (("время", "time", "часы", "clock"), ("⏰", "🕐", "⌛")),
    (("календарь", "calendar", "дата", "date"), ("📅", "🗓️")),
    (("заметка", "note", "todo", "список дел"), ("📝", "📌", "🗒️")),
    (("сообщение", "message", "chat", "чат"), ("💬", "📩", "🗨️")),
    (("звонок", "call", "позвонить"), ("📞", "📱")),
    (("фото", "photo", "picture", "снимок"), ("📷", "📸", "🖼️")),
    (("видео", "video", "ролик"), ("🎬", "📹", "▶️")),
    (("кино", "movie", "cinema", "фильм"), ("🎬", "🍿")),
    (("книга", "book", "читать", "read"), ("📖", "📚")),
    (("дом работа", "работа дом"), ("🏠", "💼")),
    (("ок", "okay", "okey", "окей", "норм"), ("👌", "✅", "👍")),
    (("нет", "no", "nope", "неа"), ("❌", "👎")),
    (("да", "yes", "ага", "yep"), ("✅", "👍")),
    (("может быть", "maybe", "perhaps", "возможно"), ("🤔", "🫤")),
    (("вау", "wow", "omg", "ого"), ("😲", "🤩", "😱")),
    (("шок", "shock", "shocked"), ("😱", "🤯", "😲")),
    (("спокойствие", "calm", "relax", "чилл", "chill"), ("😌", "🧘", "🍵")),
    (("медитация", "meditation", "йога"), ("🧘", "🕉️")),
    (("здоровье", "health", "healthy"), ("💚", "🍎", "🏃")),
    (("спасибо за", "thank you for"), ("🙏", "😊")),
    (("извини", "sorry", "прости", "сорри"), ("😔", "🙏", "🥺")),
    (("ужас", "terrible", "awful", "кошмар"), ("😱", "💀", "🤢")),
    (("отлично", "excellent", "perfect", "идеально"), ("💯", "👌", "🌟")),
    (("плохо", "bad", "ужасно"), ("👎", "😞", "💩")),
    (("дружба", "friendship", "друзья", "friends"), ("🤝", "🫂", "👫")),
    (("любовь", "love", "влюблённость"), ("❤️", "💘", "😍")),
    (("расставание", "breakup", "развод"), ("💔", "😢")),
]


def normalize_keyword(value: str) -> str:
    """Light normalisation shared with the runtime search (see emoji_search.py)."""
    value = unicodedata.normalize("NFKC", str(value)).casefold()
    value = value.replace("ё", "е").replace("’", "'").replace("`", "'")
    value = re.sub(r"[:;_\-]+", " ", value)
    value = re.sub(r"[^\w\s'.+]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def strip_variation_selectors(value: str) -> str:
    return value.replace("\ufe0f", "").replace("\ufe0e", "")


def load_emojibase(source_dir: Path) -> dict:
    data = {}
    for locale in LOCALES:
        path = source_dir / locale / "compact.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        data[locale] = {
            strip_variation_selectors(rec["unicode"]): rec for rec in records
        }
    return data


def load_shortcodes(source_dir: Path) -> dict:
    shortcodes: dict[str, list[str]] = {}
    for name in SHORTCODE_SETS:
        path = source_dir / "en" / "shortcodes" / f"{name}.json"
        if not path.exists():
            continue
        for hexcode, codes in json.loads(path.read_text(encoding="utf-8")).items():
            shortcodes.setdefault(hexcode, []).extend(codes)
    return shortcodes


def download_source(version: str) -> Path:
    import tempfile

    url = EMOJIBASE_URL.format(version=version)
    print(f"Downloading {url} ...", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as resp:  # noqa: S310
        blob = resp.read()
    target = Path(tempfile.mkdtemp(prefix="emojibase-"))
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        members = [
            m
            for m in tar.getmembers()
            if m.name.startswith(("package/en/", "package/ru/"))
            and m.name.endswith((".json",))
            and ("compact.json" in m.name or "/shortcodes/" in m.name)
        ]
        try:
            tar.extractall(target, members=members, filter="data")  # noqa: S202
        except TypeError:  # Python < 3.12 has no extraction filters
            tar.extractall(target, members=members)  # noqa: S202
    return target / "package"


def iter_catalog_emojis(categories: list[dict]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for category in categories:
        local: set[str] = set()
        for emoji in category["emojis"]:
            if emoji in local or emoji in seen:
                continue
            local.add(emoji)
            seen.add(emoji)
            ordered.append(emoji)
    return ordered


def build(source_dir: Path) -> dict:
    emojibase = load_emojibase(source_dir)
    shortcodes = load_shortcodes(source_dir)

    keywords: dict[str, dict[str, list[str]]] = {}
    missing: list[str] = []
    for emoji in iter_catalog_emojis(EMOJI_DATA):
        key = strip_variation_selectors(emoji)
        entry: dict[str, list[str]] = {}
        for locale in LOCALES:
            record = emojibase[locale].get(key)
            if record is None:
                missing.append(emoji)
                continue
            terms = [record["label"], *record.get("tags", [])]
            if locale == "en":
                for code in shortcodes.get(record["hexcode"], []):
                    terms.append(code.replace("_", " ").replace("-", " "))
            entry[locale] = terms

        for locale, extra in EXTRA_KEYWORDS.get(emoji, {}).items():
            entry.setdefault(locale, []).extend(extra)

        cleaned = {}
        for locale in LOCALES:
            seen_local = []
            for term in entry.get(locale, []):
                norm = normalize_keyword(term)
                if norm and norm not in seen_local:
                    seen_local.append(norm)
            cleaned[locale] = seen_local
        keywords[emoji] = cleaned

    # Phrases are attached to every language bucket they belong to.
    for phrases, emojis in PHRASES:
        for emoji in emojis:
            bucket = keywords.get(emoji)
            if bucket is None:
                continue
            for phrase in phrases:
                locale = "ru" if re.search(r"[а-яё]", phrase, re.IGNORECASE) else "en"
                norm = normalize_keyword(phrase)
                if norm and norm not in bucket[locale]:
                    bucket[locale].append(norm)

    if missing:
        raise SystemExit(
            "Emojis missing from emojibase-data: " + ", ".join(sorted(set(missing)))
        )

    total_terms = sum(
        len(terms) for entry in keywords.values() for terms in entry.values()
    )
    return {
        "_meta": {
            "version": 1,
            "emojibase_version": EMOJIBASE_VERSION,
            "locales": list(LOCALES),
            "emoji_count": len(keywords),
            "term_count": total_terms,
            "note": (
                "Generated by tools/build_emoji_keywords.py — do not edit by hand. "
                "Labels, tags and shortcodes: emojibase-data (MIT), based on Unicode "
                "CLDR. Curated slang/phrases: this repository (MIT)."
            ),
        },
        "emojis": keywords,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=None,
                        help="Directory with extracted emojibase-data package")
    parser.add_argument("--out", type=Path, default=OUT_FILE)
    parser.add_argument("--check", action="store_true",
                        help="Exit non-zero if the committed file is out of date")
    args = parser.parse_args(argv)

    source = args.source_dir or download_source(EMOJIBASE_VERSION)
    payload = build(source)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")) + "\n"

    if args.check:
        current = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
        if current != text:
            print("emoji_keywords.json is out of date — rebuild it.", file=sys.stderr)
            return 1
        print("emoji_keywords.json is up to date.")
        return 0

    args.out.write_text(text, encoding="utf-8")
    meta = payload["_meta"]
    print(
        f"Wrote {args.out} — {meta['emoji_count']} emojis, "
        f"{meta['term_count']} keywords ({args.out.stat().st_size / 1024:.0f} KiB)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
