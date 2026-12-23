# Multi-Chat Merger & Stream Control Dock (OBS & Meld Studio) — v1.1.0

Self-hosted local server (`merger.py`) unifying **Twitch**, **Dual YouTube (Horizontal & Vertical)**, and **Kick** live chats into a customizable **OBS Studio or Meld Studio Dock** and **transparent stream overlays**—with zero subscriptions or third-party cloud relays.

> **Estimated Setup Time:**
> - **Twitch (and optional Kick) Only:** ~5 minutes
> - **Adding Dual YouTube Live Chat:** +5–10 minutes (one-time Google Cloud setup)

## Table of Contents
- [Screenshots](#screenshots)
- [What's New in v1.1.0](#whats-new-in-v110)
- [Folder Files: Included vs. Auto-Generated](#folder-files-included-vs-auto-generated)
- [Step 1 — Create the Folder & Install Python](#step-1--create-the-folder--install-python)
- [Step 2 — Get Your Twitch OAuth Token](#step-2--get-your-twitch-oauth-token)
- [Step 3 — Set Up YouTube Authorization (Optional)](#step-3--set-up-youtube-authorization-optional)
- [Step 4 — Set Up Kick Authorization (Optional)](#step-4--set-up-kick-authorization-optional)
- [Step 5 — First-Time Launch (Two Easy Ways to Configure)](#step-5--first-time-launch-two-easy-ways-to-configure)
- [Step 6 — Add the Docks & Overlays into OBS & Meld Studio](#step-6--add-the-docks--overlays-into-obs--meld-studio)
- [Step 7 — Create a Desktop Shortcut & Pin to Windows Taskbar](#step-7--create-a-desktop-shortcut--pin-to-windows-taskbar)
- [Full Feature & Customization Reference](#full-feature--customization-reference)
- [Supported Slash Commands, Troubleshooting & Security](#supported-slash-commands-troubleshooting--security)

## Screenshots
![Screenshot 1](Screenshots/Screenshots%20(1).png)
![Screenshot 2](Screenshots/Screenshots%20(2).png)
![Screenshot 3](Screenshots/Screenshots.png)
![Screenshot 4](Screenshots/Screenshots%20(4).png)

## What's New in v1.1.0
- **6-Tab Settings Drawer (`General | Visuals | Platforms | Overlays | Activity | Bots`):** Organized controls with a `v1.1.0` version tag and direct **Help** link.
- **Click-to-Nudge Layout Lock (`🔒` / `🔓`):** Unlock the dock to reveal compact `◀`/`▶` and `▲`/`▼` arrows on bars, platform pills, buttons, and panels—rearrange anything and lock it in place.
- **Dark & Light Themes:** Switch between Dark Mode and Light Mode live under **Visuals**.
- **Twitch & Kick Ad Timers (`ADS` Pills):** Live idle, `<2m` warning (red), and active commercial countdown (green) pills in the top bar.
- **Pinned Messages (`📌`):** Pin any chat message to a top or bottom banner and unpin anytime.
- **Live Outgoing Raid Countdown:** Starting `/raid` shows a green `🚀 Raiding [Channel] (90s)` countdown pill with a **Cancel** button, turning red (`🚀 Raid Sent!`) on completion.
- **Cross-Platform Twitch Raid Notice:** Optionally auto-post customizable raid welcome messages to YouTube and Kick when raided on Twitch.
- **Expanded Viewer List (`👥`):** Separates active chatters and non-chatters under **TWITCH**, **YOUTUBE (HORIZ)**, **YOUTUBE (VERT)**, **KICK**, and **🤖 BOTS**.
- **Color-Coded Quick Tests (`🧪`):** Preview Twitch, YouTube, and Kick alerts, chat messages, TTS, and overlays with one click without saving test events to history.
- **Live Stream Title & Category Updaters:** Update stream titles and categories/games directly inside **Platforms** or via the optional **Stream Info Bar**.
- **Toggleable Hover Hints:** Built-in hover tooltips on controls (enabled by default, toggleable under **Visuals**).

## Folder Files: Included vs. Auto-Generated

### Included in This Download
- `merger.py` — The main local server, OBS/Meld dock UI, and stream overlays (builds all web pages automatically; no separate HTML/CSS files needed).
- `install.bat` — One-click installer for the required Python libraries.
- `Start_OBS.bat` — One-click launcher that starts `merger.py` minimized and opens OBS Studio.
- `Start_Meld.bat` — One-click launcher that starts `merger.py` minimized and opens Meld Studio.
- `requirements.txt` — List of Python packages used by `install.bat`.
- `.gitignore` — Prevents private token/config files from being uploaded if you fork or host on GitHub.

### Created Automatically During Setup
- `config.json` — Created automatically by the first-time setup wizard or when you click **Save & Reload** in **`⚙ Settings → Platforms`**. Stores your channel names, tokens, macros, layout preferences, and last-used YouTube stream IDs.
- `token.json` — Created automatically the first time you sign into your Google account for YouTube Data API access (refreshes automatically).
- `kick_token.json` — Created automatically when you authorize Kick via **Save & Authorize Kick** or `/kick_auth` (auto-refreshes in the background).
- `activity_history.json` — Created automatically to preserve your last 200 Activity Feed events across restarts.
- `client_secret.json` — *(You download this from Google Cloud Console in Step 3 only if you want YouTube integration.)*

## Step 1 — Create the Folder & Install Python
1. **Create a permanent folder on your PC:** Open File Explorer, go to your `C:\` drive, right-click an empty space, and choose **New → Folder** named `OBSChat` (`C:\OBSChat`). Extract all files from this release into `C:\OBSChat`.
2. **Download and install Python 3.10+:** Download from `https://www.python.org/downloads/`.
   - **CRITICAL:** On the very first screen of the Python installer, check the **"Add python.exe to PATH"** box at the bottom before clicking **Install Now**.
3. **Install the required Python libraries:**
   - Double-click `install.bat` inside `C:\OBSChat` (or open Command Prompt by pressing `Win + R`, typing `cmd`, pressing Enter, and running `py -m pip install -r requirements.txt` — which installs `pytchat`, `websockets`, `google-auth-oauthlib`, and `google-api-python-client`).

## Step 2 — Get Your Twitch OAuth Token
1. Go to `https://twitchtokengenerator.com` and select **Custom Scope Token**.
2. Check **all** of these scopes so chat, alerts, moderation, and slash commands work properly:
   - `chat:read` and `chat:edit`
   - `moderator:manage:chat_messages`, `moderator:manage:banned_users`, `moderator:manage:chat_settings`, `moderator:manage:shield_mode`, `moderator:manage:announcements`, `moderator:manage:shoutouts`, and `moderator:read:followers`
   - `channel:read:redemptions`, `channel:read:subscriptions`, `channel:read:hype_train`, and `bits:read`
   - `channel:manage:raids`, `channel:manage:broadcast`, `channel:edit:commercial`, `channel:manage:vips`, `channel:manage:moderators`, and `user:manage:whispers`
3. Click **Generate Token**, authorize your Twitch account, and copy your **Access Token** (`oauth:...` — keep this private).

## Step 3 — Set Up YouTube Authorization (Optional)
Skip this step if you only stream on Twitch/Kick. To merge up to two YouTube streams (Horizontal + Vertical) and send replies to YouTube:
1. Open the **Google Cloud Console** (`https://console.cloud.google.com`) and create a new project (e.g., `OBSChat`).
2. Go to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **APIs & Services → OAuth consent screen**, choose **External**, fill in the required app name and email fields, and add your YouTube Google email address under **Test users**.
4. Go to **APIs & Services → Credentials**, click **Create Credentials → OAuth client ID**, and select **Desktop app**.
5. Download the JSON file, rename it to `client_secret.json`, and move it into your `C:\OBSChat` folder.
6. The next time `merger.py` starts, a browser window will open once asking you to sign into your YouTube Google account and click **Allow** (this creates `token.json` so future launches connect automatically).

## Step 4 — Set Up Kick Authorization (Optional)
Skip this step if you don't stream on Kick.
1. Go to `https://kick.com` (Kick Developer Portal) and create a new **Application**.
2. Set the **Redirect URL** to: `http://localhost:8000/kick_callback`
3. Enable permissions for **reading user/channel info, reading/writing chat, subscribing to events, moderation/bans, Kicks, and Read channel points rewards information on a channel**.
4. Copy your **Client ID** and **Client Secret**.
5. Once `merger.py` is running, enter your **Kick Username**, **Client ID**, and **Client Secret** in **`⚙ Settings → Platforms → Kick`** and click **Save & Authorize Kick** (or visit `http://localhost:8000/kick_auth` in your browser—make sure it ends in `_auth`, not `_callback`).
   - *(Note: To receive incoming Kick chat messages and alerts in real time, point Kick's webhook URL in your Developer App to `http://localhost:8000/kick_webhook` via a local tunnel such as Cloudflare Tunnel or ngrok.)*

## Step 5 — First-Time Launch (Two Easy Ways to Configure)

### Way A: First-Time Terminal Setup Wizard (Automatic on First Run)
1. Double-click `merger.py` (or open Command Prompt and run `py C:\OBSChat\merger.py`).
2. Because `config.json` does not exist yet, a setup wizard appears in the terminal:
   - Enter your **Twitch Channel Name** and **Twitch OAuth Token**.
   - Enter your **Kick Username**, **Client ID**, and **Client Secret** (or press Enter to skip any platform you don't use).
   - Choose your **Bot Engine** (`mixitup`, `streamerbot`, or `streamelements`).
3. It saves `config.json` and starts the local server at `http://localhost:8000`.

### Way B: Configure Everything Visually Inside OBS / Meld (`⚙ Settings`)
If you skipped the terminal wizard or ever want to change keys later:
1. Open the dock in OBS or Meld Studio and click **`⚙ Settings` (top right) → `Platforms`** (and **`Bots`** for bot engine credentials).
2. Fill in your Twitch, Kick, YouTube, or Bot Engine fields and click **Save & Reload** (no restart needed!).

## Step 6 — Add the Docks & Overlays into OBS & Meld Studio
Make sure `merger.py` is running (or launch via `Start_OBS.bat` / `Start_Meld.bat`), then open your streaming software:

### Custom Browser Docks
- **OBS Studio:** Go to *Docks → Custom Browser Docks...*
- **Meld Studio:** Add a *Custom Browser Dock*

Give each dock a name on the left and paste its URL on the right, then click **Apply**:
- **All-in-One Dock (`http://localhost:8000/`):** Combined Activity Feed + Merged Chat + Moderation + Reply Box + Settings.
- **Chat-Only Dock (`http://localhost:8000/chat`):** Merged Chat + Moderation + Reply Box without the Activity Feed.
- **Activity-Only Dock (`http://localhost:8000/activity`):** Dedicated Activity Feed with category filter and `↻` Replay buttons.

### Transparent Stream Overlays
- **OBS Studio:** Go to *Sources → `+` → Browser*
- **Meld Studio:** Add a *Browser Layer*

Public overlays have a transparent background built in and automatically hide bot messages, alerts, and system notices while keeping them visible in your private dock:
- **Vertical Chat Overlay (`http://localhost:8000/overlay`):** Transparent bottom-up chat bubbles for your stream.
  - *Optional URL flags:* `?font=16` (font size in px), `?fade=25` (fade out messages after N seconds; `0` disables fade), `?hide=KICK,YT2` (hide specific platforms: `TW`, `YT1`, `YT2`, `KICK`).
  - *Example:* `http://localhost:8000/overlay?font=16&fade=30`
- **Horizontal Ticker Overlay (`http://localhost:8000/overlay_h`):** Auto-hiding scrolling chat ticker bar. Set **Width** to your canvas width (e.g., `1920`) and **Height** to `32`.
  - *Optional URL flags:* `?font=18`, `?speed=55` (scroll speed in px/sec), `?idle=150` (auto-hide after N seconds of quiet chat), `?hide=YT2`.

*(Tip: You can also build and copy customized overlay URLs in one click under **`⚙ Settings → Overlays`**!)*

## Step 7 — Create a Desktop Shortcut & Pin to Windows Taskbar
`Start_OBS.bat` (or `Start_Meld.bat`) launches `merger.py` minimized and starts your streaming software automatically:
1. Right-click `Start_OBS.bat` inside `C:\OBSChat` and click **Create shortcut** (or **Show more options → Create shortcut** on Windows 11).
2. Drag that shortcut onto your **Desktop** (and rename it to `OBS Multi-Chat`).
3. Right-click the shortcut, choose **Properties**, and click **Change Icon... → Browse** to `C:\Program Files\obs-studio\bin\64bit\obs64.exe` to give it the official OBS icon.
4. *(Optional — Pin to Taskbar)* Windows requires an `.exe` target to allow taskbar pinning. In that same **Properties** window, change the **Target** field to:
   ```text
   cmd.exe /c "C:\OBSChat\Start_OBS.bat"
   ```
   Click **OK**, then right-click the shortcut and choose **Pin to taskbar**.

## Full Feature & Customization Reference
- **4-Stream Live Chat Merger & Smart YouTube Auto-Find:** Combines Twitch, YouTube Horizontal (`H`), YouTube Vertical (`V`), and Kick into one color-coded feed with platform logos, Twitch subscriber/VIP/mod/founder badges, `/me` action formatting, and true Twitch threaded replies (`@`). Click **`[YT] Auto`** to automatically detect active and scheduled YouTube streams (turns **Red → Green** when connected) and sort 16:9 Horizontal into `H` and 9:16 Vertical into `V`—or click **`⇄`** to swap them anytime.
- **Unified Replies & Sub-Categorized Emotes (`😊`):** Send messages to any combination of platforms at once (the **`All`** toggle lights up blue when all active platforms are selected) and insert Twitch, Kick, YouTube, 7TV, BTTV, and FFZ emotes from a searchable tabbed picker with automatic platform routing.
- **6-Tab Settings Menu (`⚙ Settings`):**
  - **General:** Master platform toggles (Twitch, YT Horiz, YT Vert, Kick), Viewer List toggles (`Viewer List Tab`, `🤖 Bots List`, `Include Non-Chatters`), and **Reset Layout**.
  - **Visuals:** Dark/Light theme, font family & size, compact rows, timestamps, `@mention` audio chime, Activity display toggles, panel placement (Top/Bottom & Left/Right), individual bar/button visibility toggles, **Hover Hints** toggle, **Unlock Layout**, and platform display order (`▲`/`▼`).
  - **Platforms:** Per-platform credentials, Ad Pill & Viewer List toggles, Cross-Platform Raid Notice template, live Stream Title & Category updaters, and color-coded alert/chat test buttons.
  - **Overlays:** Platform visibility filters and 1-click URL builders for Vertical and Horizontal overlays.
  - **Activity:** Filter visible event types (`Follows`, `Subs/Members`, `Gift Subs`, `Bits/SC/Kicks`, `Channel Points`, `Raids`, `Shoutouts`, `Hype/Streaks`, `Bot/System`) across the 200-event saved history, plus a `↻` **Replay** button to re-fire bot alerts/commands.
  - **Bots:** Connect **Mix It Up**, **Streamer.bot**, or **StreamElements**, manage bot/ignored user lists, create custom quick macros, and click **Fetch Commands** to import commands directly from your bot.
- **Moderation, Chat & Audio Tools:** Click any username in chat or the Viewer List for a profile card (account creation date, Twitch follow date, and session message history) with `@ Reply`, Shoutout, Timeout 5m, Ban/Hide, and Unban; approve/deny held AutoMod & YouTube messages; toggle **Shield**, **Slow**, **Emote-Only**, **Sub-Only**, and **Clear Chat**; trigger Channel Points (`25¢`), Quick Macros (`⚡`), Built-in Windows TTS with hover volume slider (`🔇`/`🔊`), and Quick Tests (`🧪`).

## Supported Slash Commands, Troubleshooting & Security
- **Twitch & Cross-Platform Commands:** Type `/` in the chat box for autocomplete (`/raid`, `/unraid`, `/shoutout`, `/title`, `/game`, `/marker`, `/commercial`, `/announce`, `/shield`, `/slow`, `/emoteonly`, `/subscribers`, `/followers`, `/uniquechat`, `/clear`, `/timeout`, `/ban`, `/unban`, `/vip`, `/mod`, `/w`).
- **Troubleshooting:**
  - *Blue connection screen on startup:* Increase `timeout /t 3` to `timeout /t 4` in `Start_OBS.bat` (or `Start_Meld.bat`) or right-click the dock and select **Refresh**.
  - *"Missing authorization code or PKCE session" on Kick:* Make sure your browser address bar goes to `http://localhost:8000/kick_auth` (ending in `_auth`, not `_callback`), and check Task Manager (`Ctrl + Shift + Esc`) to ensure no duplicate background `python.exe` process is holding port `8000`.
  - *Kick OAuth `invalid_client`:* Regenerate your Client Secret in the Kick Developer Portal, save it under **`⚙ Settings → Platforms → Kick`**, and click **Save & Authorize Kick**.
  - *YouTube stream not auto-found:* Ensure your stream is set to **Public** or **Unlisted** (not Private) and scheduled within the last 12 hours, or paste the stream URL manually under **`⚙ Settings → Platforms → YouTube`**.
  - *Bot Replay (`↻`) says `Bot Error`:* Make sure **Mix It Up** (with Developer API enabled in *Mix It Up Settings → Services*) or **Streamer.bot** (with HTTP Server enabled on port `7474`) is open before clicking `↻`.
- **Security Tip — Never Share Private Files:** Never upload or share `config.json`, `token.json`, `kick_token.json`, `client_secret.json`, or a copy of `merger.py` containing your personal tokens.
