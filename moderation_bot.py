from datetime import timedelta
import discord
from discord.ext import commands
import asyncio
import os
import json

# =======================================================
# 🔧 CONFIGURATION
# =======================================================
# Token will be loaded from environment variable BOT_TOKEN or config.json
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN and os.path.exists("config.json"):
    with open("config.json", "r") as f:
        config = json.load(f)
        TOKEN = config.get("TOKEN")

if not TOKEN:
    raise ValueError("❌ Bot token not found. Add it to config.json or as BOT_TOKEN in Render environment.")

OWNER_USERNAME = "vaibhav_sharm"  # Your Discord username (without tag)

# =======================================================
# ⚙️ PREFIX HANDLER (with save support)
# =======================================================
def get_prefix(bot, message):
    try:
        with open("prefixes.json", "r") as f:
            prefixes = json.load(f)
        return prefixes.get(str(message.guild.id), "&")
    except:
        return "&"

intents = discord.Intents.all()
bot = commands.Bot(command_prefix=get_prefix, intents=intents, help_command=None)

user_warns = {}  # Warn tracking (in memory)

# =======================================================
# 🚀 EVENTS
# =======================================================
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} (ID: {bot.user.id})")
    await bot.change_presence(
        status=discord.Status.do_not_disturb,
        activity=discord.Activity(
            type=discord.ActivityType.playing,
            name="Vaibhav 😎 | Ready to moderate servers"
        ),
    )
    print("✅ Bot is ready and online!")

@bot.event
async def on_guild_join(guild):
    with open("prefixes.json", "r") as f:
        prefixes = json.load(f)
    prefixes[str(guild.id)] = "&"
    with open("prefixes.json", "w") as f:
        json.dump(prefixes, f, indent=4)

@bot.event
async def on_guild_remove(guild):
    with open("prefixes.json", "r") as f:
        prefixes = json.load(f)
    prefixes.pop(str(guild.id), None)
    with open("prefixes.json", "w") as f:
        json.dump(prefixes, f, indent=4)

# =======================================================
# 📩 Notify Owner via DM
# =======================================================
async def notify_owner(bot, msg):
    owner = discord.utils.get(bot.users, name=OWNER_USERNAME)
    if owner:
        try:
            await owner.send(msg)
        except:
            print("⚠️ Couldn't DM the owner.")
    else:
        print("⚠️ Owner not found in cache.")

# =======================================================
# ⚙️ PREFIX COMMANDS
# =======================================================
@bot.command()
async def prefix(ctx):
    with open("prefixes.json", "r") as f:
        prefixes = json.load(f)
    pre = prefixes.get(str(ctx.guild.id), "&")
    await ctx.send(f"🔹 Current prefix for **{ctx.guild.name}** is `{pre}`")

@bot.command()
@commands.has_permissions(administrator=True)
async def prefixset(ctx, new_prefix: str):
    with open("prefixes.json", "r") as f:
        prefixes = json.load(f)
    prefixes[str(ctx.guild.id)] = new_prefix
    with open("prefixes.json", "w") as f:
        json.dump(prefixes, f, indent=4)
    await ctx.send(f"✅ Prefix changed to `{new_prefix}` for **{ctx.guild.name}**!")
    await notify_owner(bot, f"🛠️ {ctx.author} changed prefix in {ctx.guild.name} to `{new_prefix}`")

# =======================================================
# 🔨 MODERATION COMMANDS
# =======================================================
@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason="No reason provided"):
    await member.kick(reason=reason)
    await ctx.send(f"👢 {member.mention} has been kicked! Reason: {reason}")
    await notify_owner(bot, f"⚠️ {ctx.author} kicked {member} | Reason: {reason}")

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason="No reason provided"):
    await member.ban(reason=reason)
    await ctx.send(f"🔨 {member.mention} has been banned! Reason: {reason}")
    await notify_owner(bot, f"🚫 {ctx.author} banned {member} | Reason: {reason}")

@bot.command()
@commands.has_permissions(ban_members=True)
async def unban(ctx, *, user_name):
    banned_users = await ctx.guild.bans()
    for ban_entry in banned_users:
        user = ban_entry.user
        if user_name.lower() == str(user).lower():
            await ctx.guild.unban(user)
            await ctx.send(f"✅ Unbanned {user.mention}")
            await notify_owner(bot, f"♻️ {ctx.author} unbanned {user}")
            return
    await ctx.send("⚠️ User not found in ban list.")

@bot.command()
@commands.has_permissions(moderate_members=True)
async def timeout(ctx, member: discord.Member, minutes: int = 5, *, reason="No reason provided"):
    duration = timedelta(minutes=minutes)
    try:
        await member.timeout(duration, reason=reason)
        await ctx.send(f"⏱️ {member.mention} has been timed out for {minutes} minutes! Reason: {reason}")
        await notify_owner(bot, f"🕒 {ctx.author} timed out {member} for {minutes} minutes | Reason: {reason}")
    except Exception as e:
        await ctx.send(f"⚠️ Failed to timeout user: {e}")

@bot.command()
@commands.has_permissions(moderate_members=True)
async def untimeout(ctx, member: discord.Member):
    await member.timeout(None)
    await ctx.send(f"🔊 {member.mention} has been unmuted (timeout removed).")
    await notify_owner(bot, f"🔈 {ctx.author} removed timeout for {member}")

# =======================================================
# ⚠️ WARN SYSTEM
# =======================================================
@bot.command()
@commands.has_permissions(kick_members=True)
async def warn(ctx, member: discord.Member, *, reason="No reason provided"):
    user_warns[member.id] = user_warns.get(member.id, 0) + 1
    warns = user_warns[member.id]
    await ctx.send(f"⚠️ {member.mention} warned for: {reason} | Total warns: {warns}/3")
    await notify_owner(bot, f"📋 {ctx.author} warned {member} | Reason: {reason} | Total warns: {warns}/3")

    if warns >= 3:
        await ctx.send(f"💢 {member.mention} reached 3 warns and has been kicked!")
        await member.kick(reason="3 warnings reached")
        await notify_owner(bot, f"🚨 {member} auto-kicked (3 warns reached)")
        user_warns.pop(member.id)

@bot.command()
@commands.has_permissions(kick_members=True)
async def removewarn(ctx, member: discord.Member):
    if member.id in user_warns and user_warns[member.id] > 0:
        user_warns[member.id] -= 1
        await ctx.send(f"✅ Removed a warning from {member.mention}. Current warns: {user_warns[member.id]}/3")
        await notify_owner(bot, f"📝 {ctx.author} removed a warning from {member}")
    else:
        await ctx.send(f"ℹ️ {member.mention} has no warnings.")

# =======================================================
# 💬 HELP COMMAND
# =======================================================
@bot.command()
async def help(ctx):
    embed = discord.Embed(
        title="🛠️ High-End Moderation Bot Commands",
        description="Made with ❤️ by Vaibhav Sharma",
        color=discord.Color.red(),
    )
    embed.add_field(name="👮 Moderation", value="`&kick`, `&ban`, `&unban`, `&timeout`, `&untimeout`", inline=False)
    embed.add_field(name="⚠️ Warnings", value="`&warn`, `&removewarn`", inline=False)
    embed.add_field(name="⚙️ Prefix", value="`&prefix`, `&prefixset <newprefix>`", inline=False)
    embed.add_field(name="💡 Info", value="This bot is always ready to keep your server safe 😎", inline=False)
    embed.set_footer(text="Made by Vaibhav Sharma | Stay Safe 💫")
    await ctx.send(embed=embed)

# =======================================================
# 🚀 RUN BOT
# =======================================================
if not os.path.exists("prefixes.json"):
    with open("prefixes.json", "w") as f:
        json.dump({}, f)

bot.run(TOKEN)
