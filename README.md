# CrewWar Verification Bot

A small, single-purpose Discord bot. It watches Discord's native Membership Screening status and grants the `Recruit` role only after a member completes screening.

It does not assign roles on join, does not read messages, and does not need a database.

## How it works

Discord sends a Guild Member Update when a member completes Membership Screening. The member's `pending` value changes from `true` to `false`. This bot listens for that exact transition and assigns the configured role.

The bot requires the privileged **Server Members Intent**. It does not require Message Content or Presence intent.

## 1. Create the Discord application and bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications).
2. Select **New Application**, name it `CrewWar Verification`.
3. Open **Bot** and select **Add Bot** if needed.
4. Under **Privileged Gateway Intents**, enable **Server Members Intent**.
   - Do not enable Message Content or Presence for this bot.
5. Reset/copy the bot token and keep it private. Never post it in Discord or send it to anyone.
6. Open **OAuth2 → URL Generator**.
7. Under Scopes, select:
   - `bot`
   - `applications.commands`
8. Under Bot Permissions, select:
   - `Manage Roles`
   - `View Channels` (not required for role assignment itself, but useful for server presence)
9. Open the generated URL and invite the bot to CrewWar.

Do not grant Administrator.

## 2. Set Discord role order

In CrewWar, open **Server Settings → Roles**.

Move the bot's highest role above `Recruit`. The bot does not need to be above administrators or moderators. Discord will not let a bot assign a role that is at or above its highest role.

Confirm the bot role has **Manage Roles**.

The target role must be named exactly `Recruit` (capital R). Avoid having multiple roles with that exact name.

## 3. Get the server ID

In Discord:
1. Open User Settings → Advanced.
2. Enable **Developer Mode**.
3. Right-click the CrewWar server icon/name.
4. Select **Copy Server ID**.

## 4. Connect to the Raspberry Pi

The Pi should be running and connected to your home network.

### Find the Pi's IP address

If you can access the Pi locally, run:

```bash
hostname -I
```

Use the first local address, usually something like `xxx.xxx.x.xxx`.

You can also find it in your router's connected-device list. The Pi hostname in this setup has previously been `Home`, so this may work on your local network:

```bash
ssh YOUR_PI_USERNAME@YOURNAME
```

If that does not resolve, use the IP address:

```bash
ssh YOUR_PI_USERNAME@xxx.xxx.x.xxx
```

Replace `YOUR_PI_USERNAME` with the Linux username you created on the Pi. Do not assume it is `pi`.

If SSH is not enabled, connect a keyboard/monitor once and enable it with:

```bash
sudo raspi-config
```

Choose **Interface Options → SSH → Enable**.

On Windows, use PowerShell or Windows Terminal. On Linux, use your terminal.

## 5. Install the bot on the Pi

After connecting over SSH:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
mkdir -p ~/crewwar-verification-bot
```

Copy the contents of this project folder onto the Pi in `~/crewwar-verification-bot`.

One easy method is to open a second terminal on your computer (not the SSH session) and use `scp` from the folder where you extracted this ZIP:

```bash
scp -r crewwar-verification-bot YOUR_PI_USERNAME@xxx.xxx.x.xxx:~/
```

Replace the username and IP with your actual values. If you use the hostname:

```bash
scp -r crewwar-verification-bot YOUR_PI_USERNAME@YOURNAME:~/
```

Back in the SSH session:

```bash
cd ~/crewwar-verification-bot
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env
```

In the `.env` file, enter:
- `DISCORD_TOKEN`: the bot token from the Developer Portal.
- `GUILD_ID`: the CrewWar server ID you copied.
- `RECRUIT_ROLE_NAME`: leave as `Recruit`.

Save in nano with **Ctrl+O**, Enter, then **Ctrl+X**.

Protect the token file:

```bash
chmod 600 .env
```

## 6. Test it manually before enabling automatic startup

From the project directory:

```bash
.venv/bin/python bot.py
```

Look for log messages indicating:
- Logged in as the bot.
- Connected to the CrewWar server.
- Recruit role found.
- Manage Roles: True.
- Bot role above Recruit: True.
- Recruit assignable: True.

If a check fails, stop the bot with **Ctrl+C** and fix the indicated Discord permission or role order.

In Discord, an administrator can run:

```text
/verification-status
```

The command displays whether the bot can find and assign `Recruit`. It is visible only in the configured CrewWar server and is restricted to administrators.

After a successful manual test, stop it with **Ctrl+C**.

## 7. Install it as a background service

From the project directory on the Pi:

```bash
chmod +x install_service.sh
./install_service.sh
```

The script creates and enables a systemd service. The bot will now:
- Start automatically when the Pi boots.
- Restart if Python exits or the network briefly drops.
- Run in the background without an open SSH window.

## 8. Everyday commands

### Check whether it is running

```bash
sudo systemctl status crewwar-verification
```

### Watch live bot logs

```bash
sudo journalctl -u crewwar-verification -f
```

Press **Ctrl+C** to stop watching logs. This does not stop the bot.

### Restart the bot

```bash
sudo systemctl restart crewwar-verification
```

### Stop the bot

```bash
sudo systemctl stop crewwar-verification
```

### Start the bot

```bash
sudo systemctl start crewwar-verification
```

### Start automatically at boot

```bash
sudo systemctl enable crewwar-verification
```

### Disable automatic startup

```bash
sudo systemctl disable crewwar-verification
```

### Disconnect from the Pi

```bash
exit
```

Closing SSH does not stop the bot once systemd is hosting it.

## 9. Test the complete workflow

Use a trusted test account that has not already joined CrewWar, or ask a trusted person to test.

1. Confirm the test member initially has no `Recruit` role.
2. Have them join CrewWar.
3. Confirm Discord's native Membership Screening appears.
4. Have them accept the rules.
5. Check the member's roles. `Recruit` should appear automatically.
6. If it does not, immediately inspect the Pi logs:

```bash
sudo journalctl -u crewwar-verification -n 100 --no-pager
```

The bot only reacts to the transition from `pending=True` to `pending=False`. It does not retroactively grant Recruit to existing members, and it intentionally does not grant the role just because someone joined.

## Troubleshooting

### Bot is online but does not assign Recruit

Check all of the following:

- Server Members Intent is enabled in the Developer Portal's Bot settings.
- The bot has Manage Roles.
- The bot's highest role is above `Recruit`.
- The role is named exactly `Recruit`.
- The bot is in the correct server and `GUILD_ID` is correct.
- Discord's native Membership Screening is enabled and the test account actually completes it.

### `/verification-status` is missing

Wait a minute, restart the service, and check the logs for `Synced` or an application-command error. The command is registered only in the configured CrewWar server.

### Bot cannot connect

Check the token in `.env`, confirm the Pi has internet access, and inspect:

```bash
sudo journalctl -u crewwar-verification -n 100 --no-pager
```

### Update the bot later

Stop the service, replace `bot.py` with the updated version, then run:

```bash
sudo systemctl restart crewwar-verification
```

## Security notes

- Never share the bot token. If it is exposed, reset it in the Developer Portal immediately and update `.env`.
- Do not commit or upload `.env` to GitHub.
- Do not grant Administrator. Manage Roles is sufficient.
- Keep the Pi updated with normal Debian security updates.

## Technical references

- [Discord: Guild Member object and Membership Screening](https://discord.com/developers/docs/resources/guild#guild-member-object)
- [Discord: Gateway Guild Member Update event](https://discord.com/developers/docs/events/gateway-events#guild-member-update)
- [discord.py: on_member_update](https://discordpy.readthedocs.io/en/stable/api.html#discord.on_member_update)
- [discord.py: Gateway Intents](https://discordpy.readthedocs.io/en/stable/intents.html)
