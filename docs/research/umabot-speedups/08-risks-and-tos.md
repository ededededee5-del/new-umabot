# Risks, ToS and guard implications

## Cygames enforcement (Global)
- Official notice (relayed by GameWith, dated 2025-07-09): Cygames detected external tools, bots and unofficial modifications, said they violate the Terms of Use, and that violating accounts will be suspended.
- Implication: any automation carries account risk; mods/packet hooks add detectable footprint on top.

## Tool-specific warnings
- Hachimi Edge docs: the project is inherently against the game's ToS.
- Icarus README: automating the game is against Cygames' ToS, carries real account risk, nothing makes it undetectable.

## Guard implications
| Item | Source public? | Guard can review? | Default |
|---|---|---|---|
| UmaAi / UmaSimulator / UmaGrandMaster | Yes (MIT) | Yes | Review + pin, run offline only |
| Torena Sim | Yes (GPL-3.0) | Yes | Review + pin |
| UmatoMusume, rockisch utils | Yes (MIT) | Yes | Review + pin |
| kairusds utils | Yes (license not stated) | Yes | Check license before reuse |
| CarrotJuicer (original) | Yes | Yes | Allowed (owner-approved) |
| Hachimi Edge | Yes | Yes | Allowed (owner-approved) |
| CarrotBlender / Global Hachimi plugin build | Discord binaries | No | Allowed (owner-approved exception, unreviewed) |
| Icarus | No (obfuscated exe) | No | Not blocked; nothing to reuse |

## License notes
- GPL-3.0 (Umalator, Torena Sim, UmamusumeResponseAnalyzer): fine to run as separate tools; copying code into UmaBot would make UmaBot GPL. UmaBot is private, so distribution obligations don't trigger unless it's shared.
- MIT (UmaAi family, UmatoMusume, rockisch): reuse with attribution.
