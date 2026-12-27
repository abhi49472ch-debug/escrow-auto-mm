
import os
import discord
from discord.ext import commands
from discord import app_commands

# ==================================================
# ESCROW AUTO MM - PRIVATE TICKET MANAGEMENT BOT
# ==================================================

TOKEN = os.getenv("DISCORD_TOKEN")

# YOUR SERVER SETTINGS
TICKET_CATEGORY_ID = 1586761839541231878
STAFF_ROLE_IDS = [1586762500744028302]
PANEL_CHANNEL_ID = 1586764285592211607

# Keep blank as requested
PAYMENT_ADDRESS = ""

# IMAGE FILES
PFP_PATH = "assets/pfp.png"
BANNER_PATH = "assets/banner.png"

# COIN OPTIONS
COINS = {
    "Bitcoin": "btc",
    "Ethereum": "eth",
    "Litecoin": "ltc",
    "Solana": "sol",
    "USDT (ERC-20)": "usdt-erc20",
    "USDC (ERC-20)": "usdc-erc20",
    "USDT (SOL)": "usdt-sol",
    "USDC (SOL)": "usdc-sol",
    "USDT (BEP-20)": "usdt-bep20",
}

# Temporary ticket data
deals = {}


# ==================================================
# BOT SETUP
# ==================================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True


class EscrowBot(commands.Bot):

    async def setup_hook(self):
        self.add_view(PanelView())
        self.add_view(RoleView())
        self.add_view(CloseTicketView())

        try:
            synced = await self.tree.sync()
            print(f"Synced {len(synced)} slash commands.")
        except Exception as error:
            print("Command sync error:", error)


bot = EscrowBot(
    command_prefix="!",
    intents=intents
)


# ==================================================
# PERMISSION CHECKS
# ==================================================

def is_staff(member):

    if not isinstance(member, discord.Member):
        return False

    if member.guild_permissions.administrator:
        return True

    if member.guild_permissions.manage_channels:
        return True

    return any(
        role.id in STAFF_ROLE_IDS
        for role in member.roles
    )


def is_participant(member, deal):

    return member.id in (
        deal["creator"],
        deal["trader"]
    )


# ==================================================
# PRIVATE TICKET PERMISSIONS
# ==================================================

def make_ticket_permissions(guild, creator, trader):

    overwrites = {
        guild.default_role:
            discord.PermissionOverwrite(
                view_channel=False
            ),

        creator:
            discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True
            ),

        trader:
            discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True
            ),

        guild.me:
            discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
                manage_messages=True
            )
    }

    # Configured staff role access
    for role_id in STAFF_ROLE_IDS:

        role = guild.get_role(role_id)

        if role:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_messages=True
            )

    # Administrator roles
    for role in guild.roles:

        if role.permissions.administrator:

            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )

    return overwrites


# ==================================================
# DELETE TICKET BUTTON
# ==================================================

class CloseTicketView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Delete Ticket",
        emoji="🗑️",
        style=discord.ButtonStyle.danger,
        custom_id="ticket_delete"
    )
    async def delete_ticket(self, interaction, button):

        if not is_staff(interaction.user):

            return await interaction.response.send_message(
                "Only authorized staff can delete tickets.",
                ephemeral=True
            )

        await interaction.response.send_message(
            "Ticket will be deleted in 5 seconds."
        )

        import asyncio
        await asyncio.sleep(5)

        await interaction.channel.delete()


# ==================================================
# DEAL CREATION MODAL
# ==================================================

class DealModal(discord.ui.Modal):

    def __init__(self, coin):

        super().__init__(title="Create Deal Ticket")

        self.coin = coin

        self.trader_id = discord.ui.TextInput(
            label="Trader Discord User ID",
            placeholder="Enter numeric Discord user ID",
            max_length=25
        )

        self.giving = discord.ui.TextInput(
            label="What are you giving?",
            style=discord.TextStyle.paragraph,
            max_length=500
        )

        self.receiving = discord.ui.TextInput(
            label="What is your trader giving?",
            style=discord.TextStyle.paragraph,
            max_length=500
        )

        self.add_item(self.trader_id)
        self.add_item(self.giving)
        self.add_item(self.receiving)

    async def on_submit(self, interaction):

        guild = interaction.guild
        creator = interaction.user

        try:

            trader = await guild.fetch_member(
                int(self.trader_id.value)
            )

        except (ValueError, discord.NotFound, discord.HTTPException):

            return await interaction.response.send_message(
                "Trader not found. Enter a valid server member ID.",
                ephemeral=True
            )

        if trader.id == creator.id:

            return await interaction.response.send_message(
                "You cannot select yourself.",
                ephemeral=True
            )

        category = guild.get_channel(TICKET_CATEGORY_ID)

        if not isinstance(category, discord.CategoryChannel):

            return await interaction.response.send_message(
                "Ticket category not found. Check the category ID.",
                ephemeral=True
            )

        prefix = COINS[self.coin]

        channel_name = (
            f"{prefix}-{creator.name}"
        ).lower()[:90]

        overwrites = make_ticket_permissions(
            guild,
            creator,
            trader
        )

        try:

            channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                reason="New private demo ticket"
            )

        except discord.HTTPException:

            return await interaction.response.send_message(
                "Ticket creation failed. Check bot permissions.",
                ephemeral=True
            )

        deals[channel.id] = {
            "coin": self.coin,
            "creator": creator.id,
            "trader": trader.id,
            "giving": self.giving.value,
            "receiving": self.receiving.value,
            "roles": {}
        }

        embed = discord.Embed(
            title="ESCROW MMs | Deal Ticket",
            description=(
                f"Welcome {creator.mention} and {trader.mention}!\n\n"
                f"**Selected Coin:** {self.coin}\n\n"
                f"**Creator is giving:**\n{self.giving.value}\n\n"
                f"**Trader is giving:**\n{self.receiving.value}\n\n"
                "**Select your roles below.**\n\n"
                "This ticket is for private deal coordination "
                "and demo review only. No payments are processed."
            ),
            color=discord.Color.gold()
        )

        await channel.send(
            content=f"{creator.mention} {trader.mention}",
            embed=embed,
            view=RoleView()
        )

        await channel.send(
            "Ticket management:",
            view=CloseTicketView()
        )

        await interaction.response.send_message(
            f"Ticket created: {channel.mention}",
            ephemeral=True
        )


# ==================================================
# COIN DROPDOWN
# ==================================================

class CoinSelect(discord.ui.Select):

    def __init__(self):

        options = [
            discord.SelectOption(
                label=coin,
                value=coin
            )
            for coin in COINS
        ]

        super().__init__(
            placeholder="Make a selection",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="coin_dropdown"
        )

    async def callback(self, interaction):

        await interaction.response.send_modal(
            DealModal(self.values[0])
        )


class PanelView(discord.ui.View):

    def __init__(self):

        super().__init__(timeout=None)
        self.add_item(CoinSelect())


# ==================================================
# SENDER / RECEIVER / RESET
# ==================================================

class RoleView(discord.ui.View):

    def __init__(self):

        super().__init__(timeout=None)

    async def select_role(self, interaction, role):

        deal = deals.get(interaction.channel_id)

        if not deal:

            return await interaction.response.send_message(
                "Deal data unavailable. Contact staff.",
                ephemeral=True
            )

        if not is_participant(interaction.user, deal):

            return await interaction.response.send_message(
                "You are not a participant in this ticket.",
                ephemeral=True
            )

        if role in deal["roles"].values():

            return await interaction.response.send_message(
                "This role has already been selected.",
                ephemeral=True
            )

        deal["roles"][interaction.user.id] = role

        await interaction.response.send_message(
            f"You selected **{role}**.",
            ephemeral=True
        )

        if len(deal["roles"]) == 2:

            await interaction.channel.send(
                "Both participants have selected their roles.\n"
                "Role selection is complete."
            )

    @discord.ui.button(
        label="Sender",
        style=discord.ButtonStyle.primary,
        custom_id="select_sender"
    )
    async def sender(self, interaction, button):

        await self.select_role(interaction, "Sender")

    @discord.ui.button(
        label="Receiver",
        style=discord.ButtonStyle.success,
        custom_id="select_receiver"
    )
    async def receiver(self, interaction, button):

        await self.select_role(interaction, "Receiver")

    @discord.ui.button(
        label="Reset",
        style=discord.ButtonStyle.secondary,
        custom_id="reset_roles"
    )
    async def reset(self, interaction, button):

        deal = deals.get(interaction.channel_id)

        if not deal:

            return await interaction.response.send_message(
                "Deal data unavailable.",
                ephemeral=True
            )

        if not is_participant(interaction.user, deal):

            return await interaction.response.send_message(
                "Participants only.",
                ephemeral=True
            )

        deal["roles"] = {}

        await interaction.response.send_message(
            "Roles reset. Both participants can select again."
        )


# ==================================================
# PANEL COMMAND
# ==================================================

@bot.tree.command(
    name="panel",
    description="Post the ESCROW MMs ticket panel"
)
@app_commands.guild_only()
async def panel(interaction: discord.Interaction):

    if interaction.channel_id != PANEL_CHANNEL_ID:

        return await interaction.response.send_message(
            "Please use /panel in the designated panel channel.",
            ephemeral=True
        )

    embed = discord.Embed(
        title="ESCROW MMs",
        description=(
            "Deals $250+: 1%\n"
            "Deals under $250: $2\n"
            "Deals under $50 are FREE\n"
            "USDT & USDC has $1 subcharge\n\n"
            "Press the dropdown below to select & initiate a deal involving:\n"
            "Bitcoin, Ethereum, Litecoin, Solana, USDT (ERC-20), "
            "USDC (ERC-20), USDT (SOL), USDC (SOL), USDT (BEP-20)."
        ),
        color=discord.Color.gold()
    )

    files = []

    if os.path.exists(PFP_PATH):

        embed.set_thumbnail(
            url="attachment://pfp.png"
        )

        files.append(
            discord.File(
                PFP_PATH,
                filename="pfp.png"
            )
        )

    if os.path.exists(BANNER_PATH):

        embed.set_image(
            url="attachment://banner.png"
        )

        files.append(
            discord.File(
                BANNER_PATH,
                filename="banner.png"
            )
        )

    await interaction.response.send_message(
        embed=embed,
        view=PanelView(),
        files=files
    )


# ==================================================
# START BOT
# ==================================================

@bot.event
async def on_ready():

    print("--------------------------------")
    print(f"Logged in as: {bot.user}")
    print("ESCROW AUTO MM is online.")
    print("--------------------------------")


if not TOKEN:

    raise RuntimeError(
        "DISCORD_TOKEN environment variable is missing."
    )

bot.run(TOKEN)
