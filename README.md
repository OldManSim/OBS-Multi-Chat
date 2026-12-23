# Multi-Chat Merger & Stream Control Dock (OBS & Meld Studio)

A lightweight, self-hosted local web server (`merger.py`) that combines **Twitch**, **Dual YouTube (Horizontal & Vertical)**, and **Kick** live chats into a customizable **OBS Studio or Meld Studio Dock** and **transparent on-screen overlays**—complete with unified replies, sub-categorized emotes, Channel Point triggers, moderation tools, Windows native TTS with live volume control, and **Mix It Up** / **Streamer.bot** / **StreamElements** integration.

> **Estimated Setup Time:**
> * **Twitch (and optional Kick) Only:** ~5 minutes
> * **Adding Dual YouTube Live Chat:** +5–10 minutes (one-time Google Cloud setup)

---
## Screenshots

![Screenshot 1](Screenshots/Screenshots%20(1).png)
![Screenshot 2](Screenshots/Screenshots%20(2).png)
![Screenshot 3](Screenshots/Screenshots.png)
![Screenshot 4](Screenshots/Screenshots%20(4).png)
![Screenshot 5](Screenshots/Screenshots%20(5).png)
![Screenshot 6](Screenshots/Screenshots%20(6).png)
![Screenshot 7](Screenshots/Screenshots%20(7).png)
![Screenshot 8](Screenshots/Screenshots%20(8).png)
![Screenshot 9](Screenshots/Screenshots%20(9).png)
![Screenshot 10](Screenshots/Screenshots%20(10).png)

---
## 1. What This Tool Does (All Included Features)

* **4-Stream Live Chat Merger:** Combines **Twitch**, **YouTube Horizontal (`H`)**, **YouTube Vertical (`V`)**, and **Kick** into one color-coded feed with platform logos, Twitch subscriber/VIP/mod/founder badges, `/me` action formatting, and threaded replies.
* **Smart YouTube Auto-Find & Swap:** Click **Auto** in the top bar to automatically detect active and scheduled YouTube streams on your channel and sort 16:9 Horizontal into **`H`** and 9:16 Vertical into **`V`**—or click **`⇄`** to swap them anytime.
* **Unified Replies & Sub-Categorized Emotes (`😊`):** Send messages to any combination of platforms at once (the **`All`** toggle lights up blue when all active platforms are selected), send true Twitch threaded replies (`@`), insert **Twitch**, **Kick**, **YouTube**, **7TV**, **BTTV**, and **FFZ** emotes from a searchable tabbed picker (with automatic platform routing), or fire 1-click **Quick Macros (`⚡`)**.
* **Interactive User Cards & Full Moderation:** Click any username in chat or the Viewer List to open their profile card (account creation date, Twitch follow date, and recent messages) with **`@ Reply`**, **`Shoutout`**, **`Timeout 5m`**, **`Ban/Hide`**, and **`Unban`**. Also supports slash command autocomplete (`/raid`, `/unraid`, `/title`, `/game`, `/marker`, `/commercial`, `/announce`, `/slow`, `/emoteonly`, `/subscribers`, `/followers`, `/shield`, `/clear`, `/timeout`, `/ban`, `/unban`, `/vip`, `/mod`, `/w`).
* **Activity Feed & Bot Replay (`↻`):** Tracks and saves up to 200 events (Follows, Subs, Gift Subs, Resubs, Bits, Raids, Hype Trains, Watch Streaks, Twitch & Kick Channel Points, YouTube Super Chats, Jewels/Gifts, Stickers, Memberships, and Kicks) with a category filter and a **`↻` Replay** button that re-fires **Mix It Up**, **Streamer.bot**, or **StreamElements** alerts/commands.
* **Collapsible Right-Side Viewer List (`👥 Viewer List`):** Pull-out drawer separating active chatters under **TWITCH**, **YOUTUBE (HORIZ)**, **YOUTUBE (VERT)**, and **KICK** headers.
* **3-Tab `⚙ Settings` Drawer (`Customize` | `Connections` | `Macros`):**
  * **Customize:** Toggle platforms, bars, live viewer counts, grand total eye counter, uptime timers, Activity Feed, Viewer List sections, timestamps, compact density, `@Mention` audio chime, font family, and chat-only text size—plus an OBS Overlay URL quick-copy builder.
  * **Connections:** Enter or update Twitch, Kick, YouTube, and Bot Engine credentials right inside OBS (hot-reloads immediately without restarting).
  * **Macros:** Add/delete custom macro buttons or click **Fetch Commands** to pull and search commands/actions directly from Mix It Up or Streamer.bot.
* **Dual Transparent OBS Overlays:** Includes a bottom-up vertical chat overlay (`/overlay`) and an auto-hiding horizontal scrolling ticker (`/overlay_h`)—bot messages and system notices stay hidden on stream while remaining visible in your private dock.

## Upcoming Features (Roadmap)
- [x] Initial release
- [ ] Add an Ads Timer/Warning For Twitch
- [ ] Add pin/unpin message functionality
- [ ] Export data to CSV

---

## 2. Folder Files: Included vs. Auto-Generated

### Included in This Download
* `merger.py` — The main local server, OBS dock UI, and stream overlays (builds all web pages automatically; no separate HTML/CSS files needed).
* `install.bat` — One-click installer for the required Python libraries.
* `Start_OBS.bat` — One-click launcher that starts `merger.py` minimized and opens OBS Studio.
* `Start_Meld.bat` — One-click launcher that starts `merger.py` minimized and opens Meld Studio.
* `requirements.txt` — List of Python packages used by `install.bat`.
* `.gitignore` — Prevents private token/config files from being uploaded if you fork or host on GitHub.

### Created Automatically During Setup
* `config.json` — Created automatically by the first-time setup wizard or when you click **Save & Reload** in **`⚙ Settings → Connections`**. Stores your channel names, tokens, macros, and last-used YouTube stream IDs.
* `token.json` — Created automatically the first time you sign into your Google account for YouTube Data API access.
* `kick_token.json` — Created automatically when you authorize Kick via `/kick_auth` (auto-refreshes in the background).
* `activity_history.json` — Created automatically to preserve your last 200 Activity Feed events across restarts.
* `client_secret.json` — *(You download this from Google Cloud Console in Step 3 only if you want YouTube integration.)*

---

## 3. Step 1 — Create the Folder & Install Python

1. **Create a permanent folder** on your PC—open File Explorer, go to your `C:\` drive, right-click an empty space, and choose **New → Folder** named **`OBSChat`** (`C:\OBSChat`). Extract all files from this release into `C:\OBSChat`.
2. **Download and install Python** from [python.org/downloads](https://python.org).
   * **CRITICAL:** On the very first screen of the Python installer, check the **"Add python.exe to PATH"** box at the bottom before clicking **Install Now**.
3. **Install the required Python libraries:**
   * Double-click **`install.bat`** inside `C:\OBSChat` (or open Command Prompt by pressing `Win + R`, typing `cmd`, pressing Enter, and running: `py -m pip install pytchat websockets google-auth-oauthlib google-api-python-client`).

---

## 4. Step 2 — Get Your Twitch OAuth Token

1. Go to [twitchtokengenerator.com](https://twitchtokengenerator.com) and select **Custom Scope Token**.
2. Check **all** of these scopes so chat, alerts, moderation, and slash commands work:
   * `chat:read` and `chat:edit`
   * `moderator:manage:chat_messages`, `moderator:manage:banned_users`, `moderator:manage:chat_settings`, `moderator:manage:shield_mode`, `moderator:manage:announcements`, `moderator:manage:shoutouts`, and `moderator:read:followers`
   * `channel:read:redemptions`, `channel:read:subscriptions`, `channel:read:hype_train`, and `bits:read`
   * `channel:manage:raids`, `channel:manage:broadcast`, `channel:edit:commercial`, `channel:manage:vips`, `channel:manage:moderators`, and `user:manage:whispers`
3. Click **Generate Token**, authorize your Twitch account, and copy your **Access Token** (keep this private).

---

## 5. Step 3 — Set Up YouTube Authorization (Optional)

Skip this step if you only stream on Twitch/Kick. To merge up to two YouTube streams (Horizontal + Vertical) and send replies to YouTube:

1. Open the [Google Cloud Console](https://google.com) and create a new project (e.g., `OBSChat`).
2. Go to **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **APIs & Services → OAuth consent screen**, choose **External**, fill in the required app name and email fields, and add your YouTube Google email address under **Test users**.
4. Go to **APIs & Services → Credentials**, click **Create Credentials → OAuth client ID**, and select **Desktop app**.
5. Download the JSON file, rename it to **`client_secret.json`**, and move it into your **`C:\OBSChat`** folder.
6. The next time `merger.py` starts, a browser window will open once asking you to sign into your YouTube Google account and click **Allow** (this creates `token.json` so future launches connect automatically).

---

## 6. Step 4 — Set Up Kick Authorization (Optional)

Skip this step if you don't stream on Kick.

1. Go to [kick.com](https://kick.com) and create a new Application.
2. Set the **Redirect URL** to: `http://localhost:8000/kick_callback`
3. Enable permissions for reading user/channel info, reading/writing chat, subscribing to events, moderation/bans, Kicks, and **Read channel points rewards information on a channel**.
4. Copy your **Client ID** and **Client Secret**.
5. Once `merger.py` is running, enter your **Kick Username**, **Client ID**, and **Client Secret** in **`⚙ Settings → Connections`** and click **Save & Authorize Kick** (or visit `http://localhost:8000/kick_auth` in your browser—make sure it ends in `_auth`, not `_callback`).
   * *(Note: To receive incoming Kick chat messages and alerts in real time, point Kick's webhook URL in your Developer App to `http://localhost:8000/kick_webhook` via a local tunnel such as Cloudflare Tunnel or ngrok.)*

---

## 7. Step 5 — First-Time Launch (Two Easy Ways to Configure)

### Way A: First-Time Terminal Setup Wizard (Automatic on First Run)
1. Double-click `merger.py` (or open Command Prompt and run `py C:\OBSChat\merger.py`).
2. Because `config.json` does not exist yet, a setup wizard appears in the terminal:
   * Enter your **Twitch Channel Name** and **Twitch OAuth Token**.
   * Enter your **Kick Username**, **Client ID**, and **Client Secret** (or press **Enter** to skip any platform you don't use).
   * Choose your **Bot Engine** (`mixitup`, `streamerbot`, or `streamelements`).
3. It saves `config.json` and starts the local server at **`http://localhost:8000`**.

### Way B: Configure Everything Visually Inside OBS (`⚙ Settings`)
If you skipped the terminal wizard or ever want to change keys later:
1. Open the dock in OBS and click **`⚙ Settings`** (top right) → **`Connections`**.
2. Fill in your Twitch, Kick, YouTube, or Bot Engine fields and click **Save & Reload** (no restart needed!).

---

## 8. Step 6 — Add the Docks & Overlays into OBS Studio

Make sure `merger.py` is running, then open **OBS Studio**:

### Custom Browser Docks (`Docks → Custom Browser Docks...`)
Give each dock a name on the left and paste its URL on the right, then click **Apply**:
* **All-in-One Dock (`http://localhost:8000/`):** Combined Activity Feed + Merged Chat + Moderation + Reply Box + Settings.
* **Chat-Only Dock (`http://localhost:8000/chat`):** Merged Chat + Moderation + Reply Box without the Activity Feed.
* **Activity-Only Dock (`http://localhost:8000/activity`):** Dedicated Activity Feed with category filter and **`↻` Replay** buttons.

### Transparent Stream Overlays (`Sources → + → Browser`)
* **Vertical Chat Overlay (`http://localhost:8000/overlay`):** Transparent bottom-up chat bubbles for your stream.
  * *Optional URL flags:* `?font=16` (font size in px), `?fade=25` (fade out messages after N seconds), `?hide=KICK,YT2` (hide specific platforms: `TW`, `YT1`, `YT2`, `KICK`).
  * *Example:* `http://localhost:8000/overlay?font=16&fade=30`
* **Horizontal Ticker Overlay (`http://localhost:8000/overlay_h`):** Auto-hiding scrolling chat ticker bar. Set **Width** to your canvas width (e.g., `1920`) and **Height** to `32`.
  * *Optional URL flags:* `?font=18`, `?speed=55` (scroll speed in px/sec), `?idle=150` (auto-hide after N seconds of quiet chat), `?hide=YT2`.

*(Tip: You can also build and copy customized overlay URLs in one click at the bottom of **`⚙ Settings → Customize`**!)*

### Using with Meld Studio

`merger.py` works natively inside **Meld Studio** with zero extra setup:

* **One-Click Launch:** Double-click **`Start_Meld.bat`** inside `C:\OBSChat` to start the local server and launch Meld Studio automatically.
* **Add the Chat & Control Dock:** In Meld Studio, open **File → Preferences → User Interface**, toggle on **Use Custom Chat Dock**, and paste **`http://localhost:8000/`** (or `http://localhost:8000/chat`) into the **Chat URL** field.
* **Add Stream Overlays:** In your scene's **Layers** panel, click **+ → Browser** and paste **`http://localhost:8000/overlay`** (vertical chat) or **`http://localhost:8000/overlay_h`** (horizontal ticker).

---

## 9. Step 7 — Create a Desktop Shortcut & Pin to Windows Taskbar

`Start_OBS.bat` launches `merger.py` minimized and starts OBS Studio automatically:

1. Right-click **`Start_OBS.bat`** inside `C:\OBSChat` and click **Create shortcut** (or **Show more options → Create shortcut** on Windows 11).
2. Drag that shortcut onto your **Desktop** (and rename it to `OBS Multi-Chat`).
3. Right-click the shortcut, choose **Properties**, and click **Change Icon...** → **Browse** to `C:\Program Files\obs-studio\bin\64bit\obs64.exe` to give it the official OBS icon.
4. *(Optional — Pin to Taskbar)* Windows requires an `.exe` target to allow taskbar pinning. In that same **Properties** window, change the **Target** field to `cmd.exe /c "C:\OBSChat\Start_OBS.bat"`, click **OK**, then right-click the shortcut and choose **Pin to taskbar**.

---

## 10. Troubleshooting & Security Tips

* **"Missing authorization code or PKCE session" on Kick:** Make sure your browser address bar goes to `http://localhost:8000/kick_auth` (ending in **`_auth`**, not `_callback`), and check Task Manager (`Ctrl + Shift + Esc`) to ensure no duplicate background `python.exe` process is holding port `8000`.
* **Bot Replay (`↻`) says Bot Error:** Make sure **Mix It Up** (with Developer API enabled in Mix It Up Settings → Services) or **Streamer.bot** (with HTTP Server enabled on port `7474`) is open before clicking **`↻`**.
* **Never Share Private Files:** Never upload or share `config.json`, `token.json`, `kick_token.json`, `client_secret.json`, or a copy of `merger.py` containing your personal tokens.
