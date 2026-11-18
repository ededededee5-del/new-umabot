# The owner's reference app for the Umabot desktop app's look ("Real", 2026-11-17)

The owner wants the Umabot app (umabot/app/web) to look like "Real" (v3.2.1, a Windows desktop app on their PC).
Claude looked through every section with computer use on 2026-11-17. It only viewed, scrolled and switched pages;
the Roblox Accounts, HWID Spoofer and Generator pages were not opened. This note records the look, not the app's
functions. Nothing from Real is copied: the Umabot app gets its own code in this style.

## Frame

- **Window.** Frameless and dark (near-black #0b0b0c-ish background, with surfaces one step lighter). Rounded corners
  (radius about 8, adjustable) and a 1 px border.
- **Title bar, left:** the logo mark, the app name and a ▾ that opens the **section switcher**, then back and forward
  arrows.
- **Title bar, right:** the avatar and name (an account menu), then minimise, maximise and close.
- **Section switcher:** a dropdown of sections. Each entry has an icon, a bold name, a grey one-line subtitle ("Home:
  Account and activity", "Settings: Customize Real") and a ✓ on the current one.
- **Sidebar per section:** a big bold section title with a ‹ to collapse it, an optional search box ("Search…"), and
  items with an outline icon and a label. The selected item sits in a slightly lighter rounded pill.
  - Secondary links go below a gap, each with a two-line label (name plus a small grey line, e.g. a URL).
  - An action can be pinned to the bottom of the sidebar (a white "Close Roblox" button), or a footer row (Sources,
    Filters).
- **Content:** a page title in bold, then small uppercase grey section headers ("THEME", "BACKGROUND", "WINDOW",
  "STARTUP").

## Components

- **Info cards.** Two-column grids of rounded cards: a small grey label on top, the value under it. Right-hand cards
  are right-aligned. Status values are coloured: "Up to date" in green, "Pro" in purple. A card can span the full
  width with a ↗ link ("Executor Test Results").
- **"What's New" list.** Version, a small "LATEST" chip, the date at the right, then bullet lines. "All updates ↗"
  sits beside the header.
- **Settings rows.** These come in groups: a rounded container with thin dividers between rows.
  - Each row has a left outline icon, a white title, a grey subtitle (one sentence) and a control on the right.
  - The controls: a toggle (green when on, white knob), a slider with its value on the right ("1.0×", "100%", "60"),
    segmented buttons (selected = a white pill with dark text, others grey: "Smooth | Snappy | Minimal", "New |
    Trending | All"), a dropdown (dark pill with ⌄), a small button ("Exclude", "Replay", "Repair", "Clear Cache"),
    or a coloured danger button ("Sign Out" with a red-tinted background).
  - Some rows have a helper line under them in grey ("Reduced motion is enabled…").
  - Collapsible groups: › chevron, title, grey description and a count chip at the right ("Colors · Palette and
    semantic hues · 9"). Expanded, each row is a name, a description and a colour swatch with a value field.
- **Theme swatches.** Cards with a four-colour strip (darkest to lightest), the name under it and a ✓ on the
  selected one, which also gets a lighter outline. Also "+ Add Custom Theme", and a syntax-theme variant whose strip
  is coloured lines.
- **Font picker.** A row of square "Aa" tiles, each in its font, with a ✓ badge on the selected one. "+" adds one.
- **Key chips.** White rounded chips with dark text ("F5", "Ctrl+Shift+F4") and a small × to clear. "Not set" is a
  grey chip.
- **Position picker.** Four mini-window cards (Top Left … Bottom Right), each showing where a toast would sit.
- **Image cards (Script Hub).**
  - A large thumbnail with rounded corners.
  - Chips over the image: top-left a dark chip with 👁 views, top-right "21d ago". Badges at the bottom-left:
    yellow "★ Featured" / "Key System", blue "Verified", green "Safe".
  - Under the image: a small icon and a category line in grey, then the title in white, bold, one line with an
    ellipsis.
  - The page has a "Featured" row (★ title, horizontal scroll), then a "New" grid of three columns, and a floating
    "↑ Back to top" pill.
- **Modal** ("Script Filters").
  - Centred over a blurred, dimmed page, with an icon, a title and a grey subtitle in the header and an × to close.
  - Sections inside: "Sources (pick one or more)", a search field, and several segmented controls.
- **Empty states.** A big faded outline icon in the centre with one grey line ("No history yet", "No saved scripts
  yet"). Or an icon tile, a bold title and a short grey paragraph ("Add an account first").
- **Welcome screen** (Editor): a big title with a grey subtitle on the left, "START" links (+ New Script,
  Browse Script Hub) and "RECENT"; on the right, "GET STARTED" action rows (icon and label in a dark rounded row).
- **Bottom panel** (Editor): tabs ("Problems | Output | Terminal", the selected one in a light pill), a drag handle,
  and a status at the right with a dot ("● Not injected") and a ⌄.
- **Account menu.** A popover with the avatar, name and plan, a "Time remaining" row, then icon rows (Settings,
  Discord, Switch Accounts, Sign out).

## Settings Real offers (the ones that matter for Umabot)

- **Appearance**
  - Theme palettes: Dark, Blue, Purple, Red, Orange, Pink, Sakura, Green, Teal, Cyan, Yellow, Indigo, Light, plus
    custom themes.
  - Interface grid overlay, app font, colourful icons, macOS button layout.
  - Title bar: version in the title bar, logo, name, account and navigation arrows.
  - Window: corner radius, border thickness and colour, rainbow border.
  - Background image (None / built-in / Add) with "pause when unfocused", a logo watermark, window opacity, and
    "solid when focused".
  - Animations on/off, animation speed, animation style, button sound.
  - Customization: colours (9), typography and layout, with Docs, Advanced and Reset all.
- **Window:** always on top, capture privacy, save window size, resizing, tray on close, start on boot.
- **Behavior**
  - Streamer mode (blur names and IDs) and auto-enable while recording.
  - Notifications: on/off, Windows notifications, duration, sound, types, size, and position (the four-corner
    picker).
  - Welcome tour replay.
  - Data: repair, reset, clear cache.
- **Keybinds:** a chip per action.
- **Connections:** a service card (status, "Start" button, Docs), Discord account, and integrations ("Not installed"
  pills).
