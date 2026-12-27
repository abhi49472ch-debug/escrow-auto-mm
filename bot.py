
import os
import re
import discord
from discord.ext import commands
from discord import app_commands

# ================= CONFIGURATION =================

TOKEN = os.getenv("DISCORD_TOKEN")

TICKET_CATEGORY_ID = 1586761839541231878
STAFF_ROLE_IDS = [1586762500744028302]
PANEL_CHANNEL_ID = 1586764285592211607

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

# Demo-only temporary ticket data.
# Data resets if the bot restarts.
deals = {}

intents = discord.Intents.default()
intents.guilds = True
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


# ================= HELPERS =================

def is_staff(member):
    return (
        member.guild_permissions.administrator
        or any(role.id in STAFF_ROLE_IDS for role in member.roles)
    )


def get_deal(channel_id):
    return deals.get(channel_id)


def participant(deal, user_id):
    return user_id in (deal["user1"], deal["user2"])


def find_member(guild, search):
    search = search.strip().lstrip("@")

    if search.isdigit():
        return guild.get_member(int(search))

    search = search.casefold()

    for member in guild.members:
        names = [
            member.name.casefold(),
            member.display_name.casefold(),
            str(member).casefold(),
        ]

        if search in names:
            return member

    return None


async def send_step(channel, title, description):
    await channel.send(f"**{title}**\n{description}")


# ================= TICKET CREATION MODAL =================

class DealModal(discord.ui.Modal, title="Create Deal Ticket"):

    trader = discord.ui.TextInput(
        label="Trader username",
        placeholder="Enter exact Discord username",
        max_length=100
    )

    user1_giving = discord.ui.TextInput(
        label="What are you giving?",
        placeholder="Describe your side of the deal",
        max_length=500,
        style=discord.TextStyle.paragraph
    )

    user2_giving = discord.ui.TextInput(
        label="What is the trader giving?",
        placeholder="Describe the trader's side",
        max_length=500,
        style=discord.TextStyle.paragraph
    )

    async def on_submit(self, interaction: discord.Interaction):

        guild = interaction.guild
        creator = interaction.user

        trader = find_member(guild, str(self.trader.value))

        if trader is None:
            await interaction.response.send_message(
                "Trader not found. Enter their exact server username.",
                ephemeral=True
            )
            return

        if trader.id == creator.id or trader.bot:
            await interaction.response.send_message(
                "Please enter another server member.",
                ephemeral=True
            )
            return

        category = guild.get_channel(TICKET_CATEGORY_ID)

        if category is None:
            await interaction.response.send_message(
                "Ticket category not found. Check the category ID.",
                ephemeral=True
            )
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            creator: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            ),
            trader: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                manage_channels=True,
                read_message_history=True
            )
        }

        for role_id in STAFF_ROLE_IDS:
            role = guild.get_role(role_id)
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_channels=True
                )

        prefix = COINS[interaction.data["components"][0]["components"][0]["value"]] if False else "deal"

        # Coin is passed by the dropdown callback.
        coin = getattr(self, "coin", "Bitcoin")
        prefix = COINS[coin]

        safe_name = re.sub(
            r"[^a-z0-9-]",
            "-",
            creator.name.lower()
        )[:35]

        channel = await guild.create_text_channel(
            name=f"{prefix}-{safe_name}",
            category=category,
            overwrites=overwrites
        )

        deals[channel.id] = {
            "user1": creator.id,
            "user2": trader.id,
            "coin": coin,
            "giving1": str(self.user1_giving.value),
            "giving2": str(self.user2_giving.value),
            "sender": None,
            "receiver": None,
            "amount": None,
            "confirmed": set(),
            "reference": None,
            "status": "OPEN"
        }

        await interaction.response.send_message(
            f"Your ticket is ready: {channel.mention}",
            ephemeral=True
        )

        # Message 1: User 1 details
        await send_step(
            channel,
            "USER 1 DEAL DETAILS",
            f"User 1: {creator.mention}\nGiving: {self.user1_giving.value}"
        )

        # Message 2: User 2 details
        await send_step(
            channel,
            "USER 2 DEAL DETAILS",
            f"User 2: {trader.mention}\nGiving: {self.user2_giving.value}"
        )

        # Message 3: Role selection
        await send_step(
            channel,
            "SELECT YOUR ROLES",
            "Choose whether you are the Sender or Receiver."
        )

        await channel.send(view=RoleView())


# ================= PANEL DROPDOWN =================

class CoinSelect(discord.ui.Select):

    def __init__(self):
        options = [
            discord.SelectOption(label=coin, value=coin)
            for coin in COINS
        ]

        super().__init__(
            placeholder="Make a selection",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):

        modal = DealModal()
        modal.coin = self.values[0]

        await interaction.response.send_modal(modal)


class PanelView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(CoinSelect())


# ================= ROLE SELECTION =================

class RoleView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    async def assign_role(self, interaction, role):

        deal = get_deal(interaction.channel_id)

        if not deal or not participant(deal, interaction.user.id):
            await interaction.response.send_message(
                "You are not a participant in this ticket.",
                ephemeral=True
            )
            return

        if deal["sender"] is not None and deal["receiver"] is not None:
            await interaction.response.send_message(
                "Both roles have already been selected.",
                ephemeral=True
            )
            return

        other_role = "receiver" if role == "sender" else "sender"

        if deal[other_role] == interaction.user.id:
            await interaction.response.send_message(
                "You already have the opposite role.",
                ephemeral=True
            )
            return

        if deal[role] not in (None, interaction.user.id):
            await interaction.response.send_message(
                "Another participant already selected this role.",
                ephemeral=True
            )
            return

        deal[role] = interaction.user.id

        await interaction.response.send_message(
            f"You selected **{role.title()}**.",
            ephemeral=True
        )

        if deal["sender"] and deal["receiver"]:

            sender = interaction.guild.get_member(deal["sender"])
            receiver = interaction.guild.get_member(deal["receiver"])

            await send_step(
                interaction.channel,
                "ROLES SELECTED",
                f"Sender: {sender.mention}\nReceiver: {receiver.mention}"
            )

            # Separate private message to receiver.
            try:
                await receiver.send(
                    "Ticket notification: You are the Receiver. "
                    "For this demo workflow, do not send anything. "
                    "Wait for the next instructions."
                )
            except discord.Forbidden:
                await interaction.channel.send(
                    "Receiver DM could not be delivered. "
                    "Please check their Discord privacy settings."
                )

            await send_step(
                interaction.channel,
                "USD AMOUNT",
                f"{sender.mention}, use the button below to enter "
                "the agreed demo amount."
            )

            await interaction.channel.send(view=AmountView())

    @discord.ui.button(
        label="Sender",
        style=discord.ButtonStyle.primary
    )
    async def sender(self, interaction, button):
        await self.assign_role(interaction, "sender")

    @discord.ui.button(
        label="Receiver",
        style=discord.ButtonStyle.success
    )
    async def receiver(self, interaction, button):
        await self.assign_role(interaction, "receiver")

    @discord.ui.button(
        label="Reset",
        style=discord.ButtonStyle.secondary
    )
    async def reset(self, interaction, button):

        deal = get_deal(interaction.channel_id)

        if not deal or not is_staff(interaction.user):
            await interaction.response.send_message(
                "Staff only.",
                ephemeral=True
            )
            return

        deal["sender"] = None
        deal["receiver"] = None
        deal["amount"] = None
        deal["confirmed"] = set()

        await interaction.response.send_message(
            "Demo roles and amount confirmation have been reset."
        )


# ================= AMOUNT MODAL =================

class AmountModal(discord.ui.Modal, title="Enter Demo USD Amount"):

    amount = discord.ui.TextInput(
        label="Agreed amount in USD",
        placeholder="Example: 13.00",
        max_length=12
    )

    async def on_submit(self, interaction):

        deal = get_deal(interaction.channel_id)

        if not deal or interaction.user.id != deal["sender"]:
            await interaction.response.send_message(
                "Only the Sender can enter the amount.",
                ephemeral=True
            )
            return

        try:
            value = float(str(self.amount.value).strip())

            if value <= 0 or value > 1000000:
                raise ValueError

            formatted = f"{value:.2f}"

        except ValueError:
            await interaction.response.send_message(
                "Enter a valid positive USD amount.",
                ephemeral=True
            )
            return

        deal["amount"] = formatted
        deal["confirmed"] = set()

        await interaction.response.send_message(
            f"Demo amount entered: **${formatted}**"
        )

        await send_step(
            interaction.channel,
            "CONFIRM THE DEAL AMOUNT",
            f"Agreed demo amount: **${formatted}**\n"
            "Both participants must confirm this amount."
        )

        await interaction.channel.send(view=ConfirmView())


class AmountView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Enter USD Amount",
        style=discord.ButtonStyle.primary
    )
    async def enter(self, interaction, button):

        deal = get_deal(interaction.channel_id)

        if not deal or interaction.user.id != deal["sender"]:
            await interaction.response.send_message(
                "Only the Sender can use this button.",
                ephemeral=True
            )
            return

        await interaction.response.send_modal(AmountModal())


# ================= BOTH PARTICIPANTS CONFIRM =================

class ConfirmView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    async def confirm(self, interaction):

        deal = get_deal(interaction.channel_id)

        if not deal or not participant(deal, interaction.user.id):
            await interaction.response.send_message(
                "Only deal participants can confirm.",
                ephemeral=True
            )
            return

        if not deal["amount"]:
            await interaction.response.send_message(
                "No demo amount has been entered.",
                ephemeral=True
            )
            return

        deal["confirmed"].add(interaction.user.id)

        await interaction.response.send_message(
            "Your confirmation has been recorded.",
            ephemeral=True
        )

        if deal["confirmed"] == {deal["user1"], deal["user2"]}:

            await send_step(
                interaction.channel,
                "BOTH PARTICIPANTS CONFIRMED",
                "Both participants confirmed the demo amount."
            )

            # Separate Deal Summary message.
            await send_step(
                interaction.channel,
                "DEAL SUMMARY",
                f"Coin: {deal['coin']}\n"
                f"Agreed demo amount: **${deal['amount']}**\n"
                "P.Address: \n"
                "Status: DEMO ONLY — NOT A PAYMENT CONFIRMATION"
            )

    @discord.ui.button(
        label="Correct",
        style=discord.ButtonStyle.success
    )
    async def correct(self, interaction, button):
        await self.confirm(interaction)

    @discord.ui.button(
        label="Incorrect",
        style=discord.ButtonStyle.danger
    )
    async def incorrect(self, interaction, button):

        deal = get_deal(interaction.channel_id)

        if not deal or not participant(deal, interaction.user.id):
            await interaction.response.send_message(
                "Only deal participants can use this button.",
                ephemeral=True
            )
            return

        deal["amount"] = None
        deal["confirmed"] = set()

        await interaction.response.send_message(
            "Amount confirmation reset. The Sender must enter it again."
        )

        sender = interaction.guild.get_member(deal["sender"])

        await interaction.channel.send(
            f"{sender.mention}, please enter the demo amount again.",
            view=AmountView()
        )


# ================= STAFF REVIEW =================

class ReviewModal(discord.ui.Modal, title="Demo Review Reference"):

    reference = discord.ui.TextInput(
        label="Review reference ID",
        placeholder="Enter a reference for manual review",
        max_length=100
    )

    async def on_submit(self, interaction):

        deal = get_deal(interaction.channel_id)

        if not deal or not is_staff(interaction.user):
            await interaction.response.send_message(
                "Staff only.",
                ephemeral=True
            )
            return

        deal["reference"] = str(self.reference.value).strip()
        deal["status"] = "UNCONFIRMED"

        await interaction.response.send_message(
            "Manual review reference recorded."
        )

        await send_step(
            interaction.channel,
            "TRANSACTION REVIEW",
            f"Transaction ID: {deal['reference']}\n"
            "Status: (1/2) UNCONFIRMED\n"
            "This bot does not verify blockchain payments."
        )

        await interaction.channel.send(view=StaffDecisionView())


class ReviewButtonView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Open Review Form",
        style=discord.ButtonStyle.primary
    )
    async def review(self, interaction, button):

        if not is_staff(interaction.user):
            await interaction.response.send_message(
                "Staff only.",
                ephemeral=True
            )
            return

        await interaction.response.send_modal(ReviewModal())


class StaffDecisionView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Release (Demo)",
        style=discord.ButtonStyle.success
    )
    async def release(self, interaction, button):

        deal = get_deal(interaction.channel_id)

        if not deal or not is_staff(interaction.user):
            await interaction.response.send_message(
                "Staff only.",
                ephemeral=True
            )
            return

        deal["status"] = "DEMO RELEASED — NO TRANSFER"
        await interaction.response.send_message(
            "Demo ticket status changed to RELEASED. "
            "No funds were moved."
        )

        await send_step(
            interaction.channel,
            "DEMO STATUS",
            "RELEASED — NO CRYPTOCURRENCY WAS TRANSFERRED."
        )

    @discord.ui.button(
        label="Cancel",
        style=discord.ButtonStyle.danger
    )
    async def cancel(self, interaction, button):

        deal = get_deal(interaction.channel_id)

        if not deal or not is_staff(interaction.user):
            await interaction.response.send_message(
                "Staff only.",
                ephemeral=True
            )
            return

        deal["status"] = "CANCELLED"

        await interaction.response.send_message(
            "Demo ticket has been cancelled."
        )

        await send_step(
            interaction.channel,
            "DEAL CANCELLED",
            "The demo ticket has been marked as cancelled."
        )


# ================= DELETE TICKET =================

class DeleteView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Delete Ticket",
        style=discord.ButtonStyle.danger
    )
    async def delete(self, interaction, button):

        if not is_staff(interaction.user):
            await interaction.response.send_message(
                "Only staff can delete this ticket.",
                ephemeral=True
            )
            return

        deals.pop(interaction.channel_id, None)

        await interaction.response.send_message(
            "Deleting ticket..."
        )

        await interaction.channel.delete(
            reason=f"Ticket deleted by {interaction.user}"
        )


# ================= COMMANDS =================

@bot.tree.command(
    name="panel",
    description="Post the deal ticket panel"
)
async def panel(interaction: discord.Interaction):

    if interaction.channel_id != PANEL_CHANNEL_ID:
        await interaction.response.send_message(
            "Use this command in the configured panel channel.",
            ephemeral=True
        )
        return

    if not is_staff(interaction.user):
        await interaction.response.send_message(
            "Staff only.",
            ephemeral=True
        )
        return

    await interaction.response.send_message(
        "Panel posted.",
        ephemeral=True
    )

    await interaction.channel.send(
        "**ESCROW MMs**\n\n"
        "Deals $250+: 1%\n"
        "Deals under $250: $2\n"
        "Deals under $50 are FREE\n"
        "USDT & USDC has $1 subcharge\n\n"
        "Press the dropdown below to select & initiate a deal "
        "involving:\n"
        "Bitcoin, Ethereum, Litecoin, Solana, USDT (ERC-20), "
        "USDC (ERC-20), USDT (SOL), USDC (SOL), USDT (BEP-20).\n\n"
        "Make a selection",
        view=PanelView()
    )


@bot.command(name="cfd")
async def cfd(ctx, channel: discord.TextChannel = None):

    if not is_staff(ctx.author):
        await ctx.reply("Staff only.")
        return

    if channel is None:
        await ctx.reply("Usage: `!cfd #ticket`")
        return

    if channel.id not in deals:
        await ctx.reply("That channel is not an active ticket.")
        return

    await channel.send(
        "Staff opened the manual demo review.",
        view=ReviewButtonView()
    )

    await ctx.reply(
        "Review button sent in the ticket. "
        "Click it to open the reference form."
    )


@bot.command(name="close")
async def close(ctx):

    if not is_staff(ctx.author):
        await ctx.reply("Staff only.")
        return

    if ctx.channel.id not in deals:
        await ctx.reply("This is not an active ticket.")
        return

    deals.pop(ctx.channel.id, None)

    await ctx.reply("Closing ticket...")
    await ctx.channel.delete(
        reason=f"Closed by {ctx.author}"
    )


# ================= STARTUP =================

@bot.event
async def on_ready():

    print(f"Logged in as {bot.user}")

    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} slash commands.")
    except Exception as error:
        print(f"Command sync error: {error}")


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is missing.")

bot.run(TOKEN)
