import discord
from discord.ext import commands
from collections import defaultdict
import time
import json
import os
import asyncio
from gtts import gTTS

from dotenv import load_dotenv


load_dotenv(dotenv_path=".env")
print("🚀 STARTING BOT...")

# ===== TOKEN =====
TOKEN = os.getenv("TOKEN")

if TOKEN is None:
    print("❌ TOKEN not found!")
    exit()

# ===== INTENTS =====
intents = discord.Intents.default()
intents.message_content = False
intents.voice_states = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ===== CONFIG =====
SPAM_LIMIT = 10
SPAM_TIME = 30
LOG_CHANNEL_NAME = "warning-log"
DATA_FILE = "warnings.json"

TARGET_CHANNELS = ["🔊𝙋𝙐𝘽𝙇𝙄𝘾 𝙑𝘾", "𝙋𝙍𝙄𝙑𝘼𝙏𝙀 𝙑𝘾"]

# ===== DATA =====
user_messages = defaultdict(list)
user_warnings = defaultdict(int)
voice_queues = {}

# ===== LOAD/SAVE =====
def load_data():
    if os.path.isfile(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                user_warnings.update(json.load(f))
        except:
            print("⚠️ warnings.json corrupted")

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(dict(user_warnings), f, indent=4)

# ===== READY =====
@bot.event
async def on_ready():
    load_data()
    print(f"🔥 Logged in as {bot.user}")

# ===== SPAM SYSTEM =====
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if isinstance(message.channel, discord.DMChannel):
        return

    if message.author.guild_permissions.administrator:
        return await bot.process_commands(message)

    now = time.time()
    user_messages[message.author.id].append(now)

    user_messages[message.author.id] = [
        t for t in user_messages[message.author.id]
        if now - t < SPAM_TIME
    ]

    if len(user_messages[message.author.id]) >= SPAM_LIMIT:

        uid = str(message.author.id)
        user_warnings[uid] += 1
        warn = user_warnings[uid]

        save_data()

        warning_msg = f"""
⚠️ {message.author.mention}

⚠️ Warning {warn}

🇧🇩 বাংলা:
ভালো হয়ে যা ভালো হতে পয়সা লাগে না। Spam করবি না সার্ভারে।

🇬🇧 English:
Do not spam in the server.

🇮🇳 Hindi:
स्पैम मत करो।

🇵🇰 Urdu:
اسپیم مت کرو۔
"""

        await message.channel.send(warning_msg)

        log_channel = discord.utils.get(message.guild.text_channels, name=LOG_CHANNEL_NAME)
        if not log_channel:
            log_channel = await message.guild.create_text_channel(LOG_CHANNEL_NAME)

        await log_channel.send(
            f"📌 {message.author} | WARN #{warn} | {message.channel.name}"
        )

        user_messages[message.author.id].clear()

    await bot.process_commands(message)

# ===== VOICE SYSTEM =====
async def queue_audio(guild_id, vc, text):

    if not vc or not vc.is_connected():
        print("❌ VC not connected")
        return

    if guild_id not in voice_queues:
        voice_queues[guild_id] = asyncio.Queue()

    queue = voice_queues[guild_id]

    filename = f"voice_{guild_id}.mp3"

    tts = gTTS(text=text, lang='bn')
    tts.save(filename)

    await queue.put(filename)

    if not hasattr(vc, "processing") or not vc.processing:
        vc.processing = True
        asyncio.create_task(process_queue(guild_id, vc))


async def process_queue(guild_id, vc):

    queue = voice_queues[guild_id]

    for _ in range(10):
        if vc.is_connected():
            break
        await asyncio.sleep(1)

    while not queue.empty():

        file = await queue.get()

        try:
            if not vc.is_connected():
                break

            if vc.is_playing():
                vc.stop()

            source = discord.FFmpegPCMAudio(file)
            vc.play(source)

            while vc.is_playing():
                await asyncio.sleep(1)

        except Exception as e:
            print("Audio error:", e)

        if os.path.exists(file):
            os.remove(file)

    vc.processing = False

# ===== VOICE EVENT =====
@bot.event
async def on_voice_state_update(member, before, after):

    if member.bot:
        return

    vc = discord.utils.get(bot.voice_clients, guild=member.guild)

    # JOIN
    if after.channel and after.channel.name in TARGET_CHANNELS:

        try:
            if not vc or not vc.is_connected():
                vc = await after.channel.connect()

            await asyncio.sleep(2)

            if not vc.is_connected():
                print("❌ Failed to connect VC")
                return

            text = f"{member.display_name} বেহেনচোদ আয়া"
            await queue_audio(member.guild.id, vc, text)

        except Exception as e:
            print("Voice join error:", e)

    # LEAVE
    if before.channel and before.channel.name in TARGET_CHANNELS and after.channel is None:

        if vc and vc.is_connected():

            text = f"{member.display_name} বেহেনচোদ চালাগেয়া"
            await queue_audio(member.guild.id, vc, text)

            await asyncio.sleep(5)

            if vc.channel and len(vc.channel.members) == 1:
                await vc.disconnect()

# ===== COMMANDS =====
@bot.command()
async def warnings(ctx, member: discord.Member = None):
    member = member or ctx.author
    warn = user_warnings.get(str(member.id), 0)
    await ctx.send(f"{member.mention} has {warn} warning(s)")

@bot.command()
@commands.has_permissions(administrator=True)
async def clearwarn(ctx, member: discord.Member):
    user_warnings[str(member.id)] = 0
    save_data()
    await ctx.send(f"{member.mention} warnings cleared")

# ===== RUN =====
bot.run(TOKEN)