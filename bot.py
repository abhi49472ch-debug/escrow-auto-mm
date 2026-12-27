import os
import discord
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Bot online: {bot.user}")


@bot.tree.command(name="panel", description="Open ESCROW MMs panel")
async def panel(interaction: discord.Interaction):

    embed = discord.Embed(
        title="ESCROW MMs",
        description=(
            "Professional Middleman Ticket System\n\n"
            "**Fee Structure**\n"
            "Deals $250+: 1%\n"
            "Deals under $250: $2\n"
            "Deals under $50: FREE\n"
            "USDT & USDC: $1 surcharge\n\n"
            "**Select Your Cryptocurrency Below**"
        ),
        color=discord.Color.gold()
    )

    coins = [
        "Bitcoin (BTC)",
        "Ethereum (ETH)",
        "Litecoin (LTC)",
        "USDT ERC-20",
        "USDC ERC-20",
        "USDT SOL",
        "USDC SOL",
        "USDT BEP-20",
        "Solana (SOL)"
    ]

    view = discord.ui.View(timeout=None)

    select = discord.ui.Select(
        placeholder="Make a selection",
        options=[
            discord.SelectOption(label=coin)
            for coin in coins
        ]
    )

    async def select_callback(interaction):
        await interaction.response.send_message(
            f"You selected **{select.values[0]}**.\n"
            "Demo ticket workflow selected.",
            ephemeral=True
        )

    select.callback = select_callback
    view.add_item(select)

    await interaction.response.send_message(
        embed=embed,
        view=view
    )


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing")

bot.run(TOKEN)
