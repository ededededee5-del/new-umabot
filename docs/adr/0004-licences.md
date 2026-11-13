# ADR 0004: Licences of borrowed code

- Status: accepted (Claude, following prompt §3; replaces the M2 design §2 allowance for GPL code)
- Context: The first build allowed copying GPL code because the bot is private. The master prompt says to respect each
  blueprint's licence and not paste code from incompatible licences. The restart follows the prompt.
- Decision:
  - MIT / BSD / Apache code may be adapted, with `# Adapted from <owner/repo> <path> (<licence>)` on the copied part.
  - GPL, AGPL, LGPL, custom and no-licence repos: ideas, formulas, constants and facts only — no code text.
  - A GPL program (for example the Umalator race simulator) may be used as a separate process if a later ADR chooses
    it; it is installed from its own release, never run from `C:\Users\edede\uma_ref`.
  - Game data read from the game's own `master.mdb` is fine to use; community datasets keep their attribution.
- Consequences: The logic survey's "port" recommendations for steve1316, lhceist41, MQA and BlazeUma become
  "reimplement from the idea". AkiraVD (MIT) and auto-derby (MIT) remain copyable with attribution.
