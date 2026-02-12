import discord
import json
import aiohttp
from discord.ext import commands, tasks
from discord import app_commands

# ---------------- CONFIG ----------------

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

TOKEN = config["token"]
CHANNEL_ID = config["yugioh_channel_id"]

# ---------------- BOT SETUP ----------------

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

BANLIST_URL = "https://www.yugioh-card.com/eu/play/forbidden-and-limited-list/"
YGOPRO_API = "https://db.ygoprodeck.com/api/v7/cardinfo.php"

# ---------------- EVENTS ----------------

@bot.event
async def on_ready():
    synced = await bot.tree.sync()
    print(f"Synced {len(synced)} command(s).")
    print(f"Logged in as {bot.user}")
    check_banlist.start()

# ---------------- SLASH COMMANDS ----------------

@bot.tree.command(
    name="status",
    description="Check if the bot is online"
)
async def status(interaction: discord.Interaction):
    await interaction.response.send_message(
        "✅ Bot is online and running!"
    )


@bot.tree.command(
    name="banlist",
    description="Get the current Yu-Gi-Oh! EU banlist"
)
async def banlist(interaction: discord.Interaction):
    await interaction.response.send_message(
        f"📜 **Yu-Gi-Oh! Forbidden & Limited List (EU)**\n🔗 {BANLIST_URL}"
    )


@bot.tree.command(
    name="liststatus",
    description="Check the banlist status of a Yu-Gi-Oh card"
)
@app_commands.describe(card_name="Exact name of the card")
async def liststatus(
    interaction: discord.Interaction,
    card_name: str
):
    await interaction.response.defer()

    params = {
        "name": card_name
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(YGOPRO_API, params=params) as response:
            if response.status != 200:
                await interaction.response.send_message(
                    f"❌ Error contacting card database."
                )
                return

            data = await response.json()

    if "data" not in data:
        await interaction.response.send_message(
            f"❓ **{card_name}** was not found in the card database."
        )
        return

    card = data["data"][0]
    baninfo = card.get("banlist_info", {})

    status = baninfo.get("ban_tcg", "Unlimited")

    if status == "Banned":
        display = "🟥 **Forbidden**"
    elif status == "Limited":
        display = "🟧 **Limited**"
    elif status == "Semi-Limited":
        display = "🟨 **Semi-Limited**"
    else:
        display = "🟩 **Unlimited / Not Restricted**"

    await interaction.followup.send(
        f"📜 **{card['name']}**\nStatus: {display}"
    )

@bot.tree.command(
    name="forcecheck",
    description="Force a banlist check right now"
)
async def forcecheck(interaction: discord.Interaction):
    await check_banlist()
    await interaction.response.send_message(
        "🔍 Banlist check complete."
    )

# ---------------- BACKGROUND TASK ----------------

@tasks.loop(hours=6)
async def check_banlist():
    async with aiohttp.ClientSession() as session:
        async with session.get(BANLIST_URL) as response:
            html = await response.text()

    marker = "Forbidden and Limited List"

    with open("last_seen.json", "r+", encoding="utf-8") as f:
        data = json.load(f)

        if data["yugioh"] == marker:
            return

        data["yugioh"] = marker
        f.seek(0)
        json.dump(data, f, indent=2)
        f.truncate()

    channel = bot.get_channel(CHANNEL_ID)
    if channel:
        await channel.send(
            "📢 **Yu-Gi-Oh! EU Banlist Update Detected!**\n"
            f"🔗 {BANLIST_URL}"
        )

# ---------------- RUN BOT ----------------

bot.run(TOKEN)

