import logging
import os
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GUILD_ID_RAW = os.getenv("GUILD_ID", "").strip()
RECRUIT_ROLE_NAME = os.getenv("RECRUIT_ROLE_NAME", "Recruit").strip()

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing. Set it in the .env file.")
if not GUILD_ID_RAW.isdigit():
    raise RuntimeError("GUILD_ID must be your CrewWar server's numeric ID.")
GUILD_ID = int(GUILD_ID_RAW)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger("crewwar-verification")

intents = discord.Intents.default()
intents.guilds = True
intents.members = True  # Required to receive Membership Screening status updates.


def find_recruit_role(guild: discord.Guild) -> Optional[discord.Role]:
    matches = [role for role in guild.roles if role.name == RECRUIT_ROLE_NAME]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        log.error("Role '%s' was not found in server '%s'.", RECRUIT_ROLE_NAME, guild.name)
    else:
        log.error(
            "Found %d roles named '%s'. Rename duplicates so the target is unambiguous.",
            len(matches), RECRUIT_ROLE_NAME
        )
    return None


class CrewWarBot(commands.Bot):
    async def setup_hook(self) -> None:
        # Register the status command only in the configured CrewWar server.
        guild_ref = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild_ref)
        synced = await self.tree.sync(guild=guild_ref)
        log.info("Synced %d application command(s) to guild %s.", len(synced), GUILD_ID)

    async def on_ready(self) -> None:
        log.info("Logged in as %s (ID: %s).", self.user, self.user.id if self.user else "unknown")
        guild = self.get_guild(GUILD_ID)
        if guild is None:
            log.error("CrewWar server %s is not visible to the bot. Check GUILD_ID and invite.", GUILD_ID)
            return
        role = find_recruit_role(guild)
        me = guild.me
        if role is None or me is None:
            return
        log.info(
            "Connected to '%s'. Recruit role ID: %s. Manage Roles: %s. "
            "Bot role above Recruit: %s. Recruit assignable: %s.",
            guild.name,
            role.id,
            me.guild_permissions.manage_roles,
            me.top_role > role,
            role.is_assignable(),
        )
        if not me.guild_permissions.manage_roles:
            log.error("The bot is missing the Manage Roles server permission.")
        if not role.is_assignable():
            log.error("Recruit cannot be assigned. Move the bot's highest role above Recruit.")

    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        if after.guild.id != GUILD_ID:
            return

        # Discord changes pending from True to False when Membership Screening is completed.
        if before.pending is not True or after.pending is not False:
            return

        role = find_recruit_role(after.guild)
        if role is None:
            return

        if role in after.roles:
            log.info("Screening completed by %s (%s); Recruit already present.",
                     after, after.id)
            return

        me = after.guild.me
        if me is None or not me.guild_permissions.manage_roles:
            log.error("Cannot assign Recruit to %s (%s): bot lacks Manage Roles.",
                      after, after.id)
            return
        if not role.is_assignable():
            log.error(
                "Cannot assign Recruit to %s (%s): role is above/equal to the bot's highest role "
                "or is otherwise not assignable. Move the bot role above Recruit.",
                after, after.id
            )
            return

        try:
            await after.add_roles(role, reason="Completed Discord Membership Screening")
            log.info("SUCCESS: Assigned '%s' to %s (%s) after Membership Screening.",
                     role.name, after, after.id)
        except discord.Forbidden:
            log.exception("Discord denied role assignment for %s (%s). Check Manage Roles and hierarchy.",
                          after, after.id)
        except discord.HTTPException:
            log.exception("Discord API error while assigning Recruit to %s (%s).", after, after.id)


bot = CrewWarBot(command_prefix="!", intents=intents)


@bot.tree.command(
    name="verification-status",
    description="Check whether CrewWar membership verification is configured correctly.",
)
@app_commands.guild_only()
@app_commands.default_permissions(administrator=True)
async def verification_status(interaction: discord.Interaction) -> None:
    if interaction.guild_id != GUILD_ID or interaction.guild is None:
        await interaction.response.send_message(
            "This bot is configured for the CrewWar server only.", ephemeral=True
        )
        return

    guild = interaction.guild
    role = find_recruit_role(guild)
    me = guild.me
    if role is None or me is None:
        await interaction.response.send_message(
            f"Configuration problem: could not find exactly one role named '{RECRUIT_ROLE_NAME}'.",
            ephemeral=True,
        )
        return

    manage_roles = me.guild_permissions.manage_roles
    hierarchy_ok = me.top_role > role
    assignable = role.is_assignable()
    overall = manage_roles and hierarchy_ok and assignable

    embed = discord.Embed(
        title="CrewWar Verification Status",
        description="Ready to assign Recruit." if overall else "Configuration needs attention.",
        color=discord.Color.green() if overall else discord.Color.orange(),
    )
    embed.add_field(name="Target role", value=f"{role.mention} (`{role.id}`)", inline=False)
    embed.add_field(name="Manage Roles permission", value="Enabled" if manage_roles else "Missing", inline=True)
    embed.add_field(name="Bot role above Recruit", value="Yes" if hierarchy_ok else "No", inline=True)
    embed.add_field(name="Recruit assignable", value="Yes" if assignable else "No", inline=True)
    embed.set_footer(text="The bot only grants Recruit after pending changes from True to False.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


bot.run(TOKEN, log_handler=None)
