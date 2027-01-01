# Multi-Chat Merger & Stream Control Dock (OBS & Meld Studio) — v1.3.0

Self-hosted local server (`merger.py`) unifying **Twitch**, **Dual YouTube (Horizontal & Vertical)**, and **Kick** live chats into a customizable **OBS Studio or Meld Studio Dock** and **transparent stream overlays**—with zero subscriptions or third-party cloud relays.

## Table of Contents
- [Screenshots](#screenshots)
- [What's New in v1.3.0](#whats-new-in-v130)
- [What's New in v1.2.2](#whats-new-in-v122)
- [What's New in v1.2.1](#whats-new-in-v121)
- [Quick Start & Installation](#quick-start--installation)
- [Platform Setup](#platform-setup)
- [OBS Studio & Meld Studio Docks](#obs-studio--meld-studio-docks)
- [Transparent Stream Overlays](#transparent-stream-overlays)
- [Full Feature & Customization Reference](#full-feature--customization-reference)
- [Supported Slash Commands & Troubleshooting](#supported-slash-commands--troubleshooting)

## What's New in v1.3.0
- **Upgraded Multi-Platform Raid Launcher (`🚀 RAID`):** Live Twitch channel status preview (`🟢 LIVE` / `🔴 Offline`), persistent `RAID BLOCKED` / `RAID OFFLINE` Activity Feed warnings, clickable Recent Raid chips, customizable Raid Message with one-click Copy and optional auto-post, and a 30-second unlocking dual app-window **Raid Now** shortcut.
- **Twitch Polls, Predictions, VOD Markers & Clips (`📊` / `🚩` / `🎬`):** Launch and resolve Twitch Polls & Predictions, drop VOD markers, and create/copy 30-second Twitch clips directly from the dock.
- **Instant Chat Filters & Private Viewer Notes:** Filter live chat (`All | @Mentions | First-Time | Mods / VIPs`) in real time and save private notes on any viewer's User Card.
- **Custom Brand Accent & Highlight Colors (`Settings → Visuals`):** Customize your dock accent color, chat row style (`Classic Striped`, `Rounded Cards`, `Minimal Flat`), and highlight tints for `@Mentions`, `First-Time Chatters`, and `Raiders`.

## What's New in v1.2.2
- **Multi-Platform Raid & Stream End Popup (`🚀 RAID`):** Launch raids or shoutouts across **Twitch**, **Kick**, **YouTube Horizontal**, and **YouTube Vertical** from one top-bar button, with live 90s Twitch raid countdown, **Raid Now**, **Cancel**, and one-click **YouTube Studio Live Control Room** tabs for Live Redirect.
- **One-Click End YouTube Broadcasts:** End **YouTube Horizontal**, **YouTube Vertical**, or **Both** directly from the Raid & Stream End popup via the YouTube Data API.
- **Clean Platform-Only Pinning (`📌`):** Pins messages directly to Twitch, YouTube, and Kick (`/pin`) while logging **`PINNED`** and **`UNPINNED`** cleanly in the Activity Feed without dock banner clutter or echo spam.

## What's New in v1.2.1
- **Security & Reliability Hardening:**
  - **Encrypted Twitch IRC (TLS/SSL Port 6697):** Twitch chat and OAuth tokens connect exclusively over TLS (`irc.chat.twitch.tv:6697`) instead of plaintext port 6667.
  - **Localhost-Only Binding (`127.0.0.1:8000`), DNS-Rebinding & CSRF Protection:** Locks the local dock server strictly to `127.0.0.1`, validates `Host` and `Origin` headers (`403` on unauthorized requests), and enforces `X-Content-Type-Options: nosniff` and `X-Frame-Options: SAMEORIGIN`.
  - **Mix It Up Safeguards Respected:** Developer API calls use `"IgnoreRequirements": False` so user roles, cooldowns, and currency rules are always honored.
  - **Kick Webhook RSA-SHA256 Signature Verification & Custom Redirect URI:** Verifies Kick's `Kick-Event-Signature` public key on incoming webhooks (`401` on invalid signatures) and adds a configurable **OAuth Redirect URI** in **Settings → Platforms → Kick** for HTTPS domains/tunnels.
  - **Plain-Text Endpoints, Non-Admin Launcher & Pinned Dependencies:** Uses clean human-readable URLs, non-admin startup in `Start_OBS.bat` (with automatic Chrome-to-Edge pop-out fallback), and pinned versions in `requirements.txt`.
- **Stream Controls & Quality-of-Life Upgrades:**
  - **Live-Only `Snooze +5m` & 4-Stage Ad Timer:** Cycles **Grey (Idle) → Yellow (`<2m` Warning) → Green (Active) → Red (`ADS OVER`)**, and lights up **`Snooze +5m`** only when Twitch is live with a scheduled ad break and available snoozes.
  - **Stream Tools Popup (`Macros | Chat TTS | Quick Tests`):** Combines Quick Macros, Windows TTS with volume slider, and Quick Event/Chat Tests into one compact 3-tab popup.
  - **Chat Scroll Lock & Real Platform Pinning:** Adds a quick scroll-lock toggle beside the `Chat` button and broadcasts message pins (`📌`) to Twitch announcements and YouTube live chat.
  - **Streamlined Settings & 4-Way Layout Customization:** Adds one-click Layout Presets, clean dropdown controls, movable invisible spacers (`◀ ▲ ▼ ▶`), whole-section reordering (`▲ ▼`), Activity Feed drag-resizing, and automatic layout sync between OBS docks and pop-out windows.
  - **Built-In Updates & Diagnostics:** Includes a read-only GitHub release & Python dependency version checker plus an auto-pruning 7-day `error_log.txt` (with automatic token redaction) under **Settings → General**.

## What's New in v1.1.0
- **6-Tab Settings Drawer (`General | Visuals | Platforms | Overlays | Activity | Bots`):** Organized controls with a version tag and direct **Help** link.
- **Click-to-Nudge Layout Lock (`🔒` / `🔓`):** Unlock the dock to rearrange bars, platform pills, buttons, and sections—then lock it in place.
- **Dark & Light Themes:** Switch between Dark Mode and Light Mode live under **Visuals**.
- **Live Outgoing Raid Countdown:** Starting `/raid` shows a green `🚀 Raiding [Channel] (90s)` countdown pill with a **Cancel** button, turning red (`🚀 Raid Sent!`) on completion.
- **Cross-Platform Twitch Raid Notice:** Optionally auto-post customizable raid welcome messages to YouTube and Kick when raided on Twitch.
- **Expanded Viewer List (`👥`):** Separates active chatters and non-chatters under **TWITCH**, **YOUTUBE (HORIZ)**, **YOUTUBE (VERT)**, **KICK**, and **🤖 BOTS**.
- **Live Stream Title & Category Updaters:** Update stream titles and categories/games directly inside **Platforms**.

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
  - **General:** Master platform toggles (Twitch, YT Horiz, YT Vert, Kick), 1-click Dock URL copy buttons, Viewer List position & bot/non-chatter toggles, **Updates & Diagnostics** checker (`error_log.txt`), and **Reset All Layout & Visuals**.
  - **Visuals:** Quick Layout Presets (`Default`, `Compact`, `Pop-Out Window`, `Minimal`), Dark/Light theme, row density, font family & size, Twitch Ad Pill & `Snooze +5m` visibility, panel placement, collapsible fine-tuning drawer, and platform display order (`▲`/`▼`).
  - **Platforms:** Per-platform credentials, Kick custom OAuth Redirect URI, Cross-Platform Raid Notice template, live Stream Title & Category updaters, and color-coded alert/chat test buttons.
  - **Overlays:** Platform visibility filters and 1-click URL builders for Vertical and Horizontal overlays.
  - **Activity:** Filter visible event types (`Follows`, `Subs/Members`, `Gift Subs`, `Bits/SC/Kicks`, `Channel Points`, `Raids`, `Shoutouts`, `Hype/Streaks`, `Bot/System`).
  - **Bots:** Connect **Mix It Up**, **Streamer.bot**, or **StreamElements**, manage bot/ignored user lists, create custom quick macros, and import commands directly from your bot.
- **Moderation, Chat & Audio Tools:** Click any username for a profile card with session message history, `@ Reply`, Shoutout, Timeout, Ban/Hide, and Unban; approve/deny held AutoMod & YouTube messages; toggle **Shield**, **Slow**, **Emote-Only**, **Sub-Only**, and **Clear Chat**; trigger Channel Points (`25¢`), Emotes (Twitch, Kick, YouTube, 7TV, BTTV, FFZ), and open **Stream Tools (`🧰`)** for Quick Macros, Windows TTS with volume slider, and Quick Tests.

## Supported Slash Commands & Troubleshooting
- **Twitch & Cross-Platform Commands:** Type `/` in the chat box for autocomplete (`/raid`, `/unraid`, `/shoutout`, `/title`, `/game`, `/marker`, `/commercial`, `/announce`, `/shield`, `/slow`, `/emoteonly`, `/subscribers`, `/followers`, `/uniquechat`, `/clear`, `/timeout`, `/ban`, `/unban`, `/vip`, `/mod`, `/w`).
- **Troubleshooting:**
  - *Blue connection screen on startup:* Increase `timeout /t 3` to `timeout /t 4` in `Start_OBS.bat` or right-click the dock and select **Refresh**.
  - *Kick OAuth `invalid_client`:* Regenerate your Client Secret in the Kick Developer Portal, save it under **Platforms → Kick**, and click **Save & Authorize Kick**.
  - *YouTube stream not auto-found:* Ensure your stream is set to **Public** or **Unlisted** (not Private) and scheduled within the last 12 hours, or paste the stream URL manually under **Platforms → YouTube**.
