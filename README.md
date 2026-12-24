# Multi-Chat Merger & Stream Control Dock (OBS & Meld Studio) — v1.2.0

Self-hosted local server (`merger.py`) unifying **Twitch**, **Dual YouTube (Horizontal & Vertical)**, and **Kick** live chats into a customizable **OBS Studio or Meld Studio Dock** and **transparent stream overlays**—with zero subscriptions or third-party cloud relays.

## Table of Contents
- [Screenshots](#screenshots)
- [What's New in v1.2.0](#whats-new-in-v120)
- [Quick Start & Installation](#quick-start--installation)
- [Platform Setup](#platform-setup)
- [OBS Studio & Meld Studio Docks](#obs-studio--meld-studio-docks)
- [Transparent Stream Overlays](#transparent-stream-overlays)
- [Full Feature & Customization Reference](#full-feature--customization-reference)
- [Supported Slash Commands & Troubleshooting](#supported-slash-commands--troubleshooting)

## What's New in v1.2.0 (Security Hardening)
- **Encrypted Twitch IRC (TLS/SSL Port 6697):** Twitch chat and OAuth tokens now connect exclusively over TLS (irc.chat.twitch.tv:6697) instead of plaintext port 6667.
- **Localhost-Only Server Binding (127.0.0.1:8000) & CSRF Guard:** Locks the local dock server strictly to 127.0.0.1 and blocks cross-origin browser POST requests (403).
- **Mix It Up Safeguards Respected:** Updated Developer API calls to "IgnoreRequirements": False so user roles, cooldowns, and currency rules are always honored.
- **Kick Webhook RSA Signature Verification & Custom Redirect URI:** Verifies Kick's Kick-Event-Signature public key on incoming webhooks (401 on invalid signatures) and adds a configurable **OAuth Redirect URI** setting in **Platforms → Kick** for HTTPS domains/tunnels.
- **Hardened Payload Sanitization & Headers:** Enforced strict URL (https://) and hex color sanitization alongside X-Content-Type-Options: nosniff and X-Frame-Options: SAMEORIGIN headers.
- **Transparent Plain-Text Endpoints, Non-Admin Launcher & Pinned Dependencies:** Removed all encoded URL builders, removed unnecessary UAC admin elevation (-Verb RunAs) from Start_OBS.bat, and pinned exact dependency versions in `requirements.txt`.

## What's New in v1.1.0
- **6-Tab Settings Drawer (`General | Visuals | Platforms | Overlays | Activity | Bots`):** Organized controls with a version tag and direct **Help** link.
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

## Screenshots
![Screenshot 1](Screenshots/Screenshots%20(1).png)
![Screenshot 2](Screenshots/Screenshots%20(2).png)
![Screenshot 3](Screenshots/Screenshots.png)
![Screenshot 4](Screenshots/Screenshots%20(4).png)

## Quick Start & Installation
1. **Install Python 3.10+:** Make sure **Add Python to PATH** is checked during installation.
2. **Install Dependencies:** Double-click `install.bat` (or run `py -m pip install -r requirements.txt`).
3. **Launch:** Double-click `Start_OBS.bat` (for OBS Studio) or `Start_Meld.bat` (for Meld Studio). On first run, follow the quick terminal setup wizard or open **`⚙ Settings → Platforms`** inside the dock.

## Platform Setup
- **Twitch:** Enter your channel name and OAuth token (`oauth:...`) under **Platforms → Twitch**. Once saved, Twitch reconnects automatically on every launch.
- **YouTube (Horizontal & Vertical):** Place your Google Cloud OAuth `client_secret.json` inside the app folder and sign in once when prompted (`token.json` refreshes automatically). Click **`[YT] Auto`** to detect your active/scheduled streams (turns **Red → Green** when connected) or paste stream URLs/IDs under **Platforms → YouTube**, and click **`⇄`** to swap Horizontal and Vertical slots.
- **Kick:** Create a Kick Developer App with Redirect URI `http://localhost:8000/kick_callback`, enter your Kick username, Client ID, and Client Secret under **Platforms → Kick**, and click **Save & Authorize Kick** (opens in your default browser and saves auto-refreshing `kick_token.json`).

## OBS Studio & Meld Studio Docks
Add any of these local URLs as a **Custom Browser Dock** (OBS: *Docks → Custom Browser Docks*; Meld Studio: *Custom Browser Dock*):
- **Combined Chat + Activity + Controls:** `http://localhost:8000/`
- **Chat Only Dock:** `http://localhost:8000/chat`
- **Standalone Activity Feed Dock:** `http://localhost:8000/activity`

## Transparent Stream Overlays
Copy pre-configured overlay URLs directly from **`⚙ Settings → Overlays`** and add them as **Browser Sources** (transparent background built-in; public overlays automatically filter out alerts, bots, and system notices):
- **Vertical Chat Overlay:** `http://localhost:8000/overlay` (supports `?font=16&fade=0&hide=KICK`)
- **Horizontal Ticker Overlay:** `http://localhost:8000/overlay_h` (supports `?font=18&speed=55&idle=150&hide=KICK`)

## Full Feature & Customization Reference
- **6-Tab Settings Menu (`⚙ Settings`):**
  - **General:** Master platform toggles (Twitch, YT Horiz, YT Vert, Kick), Viewer List toggles (`Viewer List Tab`, `🤖 Bots List`, `Include Non-Chatters`), and **Reset Layout**.
  - **Visuals:** Dark/Light theme, font family & size, compact rows, timestamps, `@mention` audio chime, Activity display toggles, panel placement (Top/Bottom & Left/Right), individual bar/button visibility toggles, **Hover Hints** toggle, **Unlock Layout**, and platform display order (`▲`/`▼`).
  - **Platforms:** Per-platform credentials, Ad Pill & Viewer List toggles, Cross-Platform Raid Notice template, live Stream Title & Category updaters, and color-coded alert/chat test buttons.
  - **Overlays:** Platform visibility filters and 1-click URL builders for Vertical and Horizontal overlays.
  - **Activity:** Filter visible event types (`Follows`, `Subs/Members`, `Gift Subs`, `Bits/SC/Kicks`, `Channel Points`, `Raids`, `Shoutouts`, `Hype/Streaks`, `Bot/System`).
  - **Bots:** Connect **Mix It Up**, **Streamer.bot**, or **StreamElements**, manage bot/ignored user lists, create custom quick macros, and import commands directly from your bot.
- **Moderation, Chat & Audio Tools:** Click any username for a profile card with session message history, `@ Reply`, Shoutout, Timeout, Ban/Hide, and Unban; approve/deny held AutoMod & YouTube messages; toggle **Shield**, **Slow**, **Emote-Only**, **Sub-Only**, and **Clear Chat**; trigger Channel Points (`25¢`), Emotes (Twitch, Kick, YouTube, 7TV, BTTV, FFZ), Quick Macros (`⚡`), Built-in Windows TTS with hover volume slider (`🔇`/`🔊`), and Quick Tests (`🧪`).

## Supported Slash Commands & Troubleshooting
- **Twitch & Cross-Platform Commands:** Type `/` in the chat box for autocomplete (`/raid`, `/unraid`, `/shoutout`, `/title`, `/game`, `/marker`, `/commercial`, `/announce`, `/shield`, `/slow`, `/emoteonly`, `/subscribers`, `/followers`, `/uniquechat`, `/clear`, `/timeout`, `/ban`, `/unban`, `/vip`, `/mod`, `/w`).
- **Troubleshooting:**
  - *Blue connection screen on startup:* Increase `timeout /t 3` to `timeout /t 4` in `Start_OBS.bat` or right-click the dock and select **Refresh**.
  - *Kick OAuth `invalid_client`:* Regenerate your Client Secret in the Kick Developer Portal, save it under **Platforms → Kick**, and click **Save & Authorize Kick**.
  - *YouTube stream not auto-found:* Ensure your stream is set to **Public** or **Unlisted** (not Private) and scheduled within the last 12 hours, or paste the stream URL manually under **Platforms → YouTube**.
