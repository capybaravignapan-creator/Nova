import os
from threading import Thread
import discord
from discord.ext import commands
from flask import Flask
from pymongo import MongoClient

# --- 1. Tiny Web Server for Render + UptimeRobot ---
app = Flask("")


@app.route("/")
def home():
  return "Bot is alive!"


def run_web():
  port = int(os.environ.get("PORT", 8080))
  app.run(host="0.0.0.0", port=port)


def keep_alive():
  t = Thread(target=run_web)
  t.start()


# --- 2. MongoDB Setup ---
MONGO_URI = os.getenv("MONGO_URI")
TOKEN = os.getenv("DISCORD_TOKEN")

cluster = MongoClient(MONGO_URI)
db = cluster["discord_bot"]
points_collection = db["points"]

# --- 3. Discord Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
  print(f"Logged in as {bot.user.name} (ID: {bot.user.id})")
  print("Bot is online and connected to MongoDB!")
@bot.event
async def on_message(message):
  print(f"Saw message: {message.author} -> {message.content!r}", flush=True)
  await bot.process_commands(message)
  

# Command 1: Add Nova Points (Admin only)
@bot.command()
@commands.has_permissions(administrator=True)
async def addpoints(ctx, member: discord.Member, amount: int):
  query = {"user_id": member.id}
  user_data = points_collection.find_one(query)

  if user_data is None:
    new_points = amount
    points_collection.insert_one({"user_id": member.id, "points": new_points})
  else:
    new_points = user_data["points"] + amount
    points_collection.update_one(query, {"$set": {"points": new_points}})

  embed = discord.Embed(
      title="<a:Novasuccess:1580051079033524314> Nova Points Added",
      description=(
          f"Added **__{amount}__ Nova Points** <:NovaPoint:1580254987001266277> to {member.mention}!\n"
          f"New Balance: **__{new_points}__ Nova Points** <:NovaPoint:1580254987001266277>"
      ),
      color=discord.Color.green(),
  )
  embed.set_thumbnail(url=member.display_avatar.url)
  await ctx.send(embed=embed)


# Command 2: Remove Nova Points (Admin only)
@bot.command()
@commands.has_permissions(administrator=True)
async def removepoints(ctx, member: discord.Member, amount: int):
  query = {"user_id": member.id}
  user_data = points_collection.find_one(query)

  current_points = user_data["points"] if user_data else 0
  new_points = max(0, current_points - amount)

  if user_data is None:
    points_collection.insert_one({"user_id": member.id, "points": 0})
  else:
    points_collection.update_one(query, {"$set": {"points": new_points}})

  embed = discord.Embed(
      title="🔻 Nova Points Removed",
      description=(
          f"Removed **__{amount}__ Nova Points** <:NovaPoint:1580254987001266277> from {member.mention}!\n"
          f"New Balance: **__{new_points}__ Nova Points** <:NovaPoint:1580254987001266277>"
      ),
      color=discord.Color.red(),
  )
  embed.set_thumbnail(url=member.display_avatar.url)
  await ctx.send(embed=embed)


# Command 3: Check Nova Points
@bot.command()
async def checkpoints(ctx, member: discord.Member = None):
  target_user = member or ctx.author
  user_data = points_collection.find_one({"user_id": target_user.id})
  total_points = user_data["points"] if user_data else 0

  embed = discord.Embed(
      title="<a:Novasuccess:1580051079033524314> Nova Points Balance",
      description=(
          f"{target_user.mention} currently has **__{total_points}__ Nova"
          " Points** <:NovaPoint:1580254987001266277>"
      ),
      color=discord.Color.gold(),
  )
  embed.set_thumbnail(url=target_user.display_avatar.url)
  await ctx.send(embed=embed)


# Command 4: Nova Points Leaderboard (Top 10)
@bot.command()
async def leaderboard(ctx):
  top_users = list(points_collection.find().sort("points", -1).limit(10))

  if not top_users:
    await ctx.send("No one has any **Nova Points** yet!")
    return

  medals = ["🥇", "🥈", "🥉"]
  lines = []

  for index, user_doc in enumerate(top_users):
    user_id = user_doc["user_id"]
    pts = user_doc.get("points", 0)
    rank = medals[index] if index < 3 else f"**#{index + 1}**"
    lines.append(f"{rank} <@{user_id}> — **__{pts}__ Nova Points** <:NovaPoint:1580254987001266277>")

  embed = discord.Embed(
      title="🏆 Nova Points Leaderboard",
      description="\n".join(lines),
      color=discord.Color.gold(),
  )
  if ctx.guild and ctx.guild.icon:
    embed.set_thumbnail(url=ctx.guild.icon.url)

  await ctx.send(embed=embed)


# Error handling
@addpoints.error
async def addpoints_error(ctx, error):
  if isinstance(error, commands.MissingPermissions):
    await ctx.send(
        "<:NovaDeny:1580051152043511859> You need Administrator permissions to give Nova Points."
    )
  elif isinstance(error, commands.MissingRequiredArgument):
    await ctx.send(
        "<:NovaError:1580243188755468419> Usage: `!addpoints @user amount` (Example: `!addpoints @Alex 50`)"
    )
  elif isinstance(error, commands.BadArgument):
    await ctx.send(
        "<:NovaError:1580243188755468419> Please mention a valid user and enter a whole number."
    )


@removepoints.error
async def removepoints_error(ctx, error):
  if isinstance(error, commands.MissingPermissions):
    await ctx.send(
        "<:NovaDeny:1580051152043511859> You need Administrator permissions to remove Nova Points."
    )
  elif isinstance(error, commands.MissingRequiredArgument):
    await ctx.send(
        "<:NovaError:1580243188755468419> Usage: `!removepoints @user amount` (Example: `!removepoints @Alex"
        " 20`)"
    )
  elif isinstance(error, commands.BadArgument):
    await ctx.send(
        "<:NovaError:1580243188755468419> Please mention a valid user and enter a whole number."
    )


@checkpoints.error
async def checkpoints_error(ctx, error):
  if isinstance(error, commands.BadArgument):
    await ctx.send(
        "<:NovaError:1580243188755468419> Could not find that user. Usage: `!checkpoints` or `!checkpoints"
        " @user`"
    )


# Start web server & bot
keep_alive()
bot.run(TOKEN)
