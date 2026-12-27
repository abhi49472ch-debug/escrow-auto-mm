
import os
import discord
from discord.ext import commands
from pathlib import Path

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


class CoinSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Bitcoin", description="Bitcoin (BTC)", emoji="₿"),
            discord.SelectOption(label="Ethereum", description="Ethereum (ETH)", emoji="♦"),
            discord.SelectOption(label="Litecoin", description="Litecoin (LTC)", emoji="Ł"),
            discord.SelectOption(label="Solana", description="Solana (SOL)"),
            discord.SelectOption(label="USDT (ERC-20)"),
            discord.SelectOption(label="USDC (ERC-20)"),
            discord.SelectOption(label="USDT (SOL)"),
            discord.SelectOption(label="USDC (SOL)"),
            discord.SelectOption(label="USDT (BEP-20)"),
        ]

        super().__init__(
            placeholder="Make a selection",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"You selected **{self.values[0]}**.\n"
            "Demo deal workflow selected.",
            ephemeral=True
        )


class PanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(CoinSelect())


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Online: {bot.user}")


@bot.tree.command(
    name="panel",
    description="Open ESCROW MMs panel"
)
async def panel(interaction: discord.Interaction):

    embed = discord.Embed(
        title="ESCROW MMs",
        description=(
            "*Cryptocurrency Middleman Service*\n\n"
            "💰 **FEE STRUCTURE**\n\n"
            "Deals $250+: **1%**\n"
            "Deals under $250: **$2**\n"
            "Deals under $50: **FREE**\n"
            "USDT & USDC: **$1 subcharge**\n\n"
            "Press the dropdown below to select & "
            "initiate a deal involving:\n\n"
            "Bitcoin, Ethereum, Litecoin, Solana, "
            "USDT (ERC-20), USDC (ERC-20), "
            "USDT (SOL), USDC (SOL), USDT (BEP-20)."
        ),
        color=discord.Color.gold()
    )

    pfp_path = Path("assets/pfp.png")
    banner_path = Path("assets/banner.png")

    if not pfp_path.exists() or not banner_path.exists():
        await interaction.response.send_message(
            "PFP or banner image missing. Check the assets folder.",
            ephemeral=True
        )
        return

    pfp = discord.File(pfp_path, filename="pfp.png")
    banner = discord.File(banner_path, filename="banner.png")

    embed.set_thumbnail(url="attachment://pfp.png")
    embed.set_image(url="attachment://banner.png")

    await interaction.response.send_message(
        embed=embed,
        view=PanelView(),
        files=[pfp, banner]
    )


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing!")

bot.run(TOKEN)
