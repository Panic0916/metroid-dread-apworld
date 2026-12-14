# Metroid Bread for Archipelago

## Install the world

1. Get `metroid_bread.apworld`.
2. Copy it into Archipelago’s **`custom_worlds`** folder.
3. Restart Archipelago (Launcher / Generate).

The client Hub lives inside this world package (and inside the `.apworld`).

**Updates:** Hub (startup check + **Check for updates** in the Log toolbar) and the Hub Setup Wizard can download a newer `metroid_bread.apworld` from [GitHub Releases](https://github.com/Dummydud3/metroid-dread-apworld/releases) when remote `world_version` is ahead of local. You are always prompted before download. Builds from *before* this feature still need one manual install of a release that includes the updater. In this fork the updater still checks the original repository, so decline its offers to keep kaiHEN support (see [Play on Switch 2](#play-on-switch-2-kaihen)).

## Generate / play

1. Add a YAML with `game: Metroid Bread` (or use the Archipelago host/YAML UI).
2. Generate as usual and host the multiworld.
3. Open the **Metroid Bread Client** (below), connect, patch, and play.

RemoteLua TCP details (listen vs connect, passive retry): see [docs/remote_lua_connection.md](docs/remote_lua_connection.md).

## Play on Switch 2 (kaiHEN)

This fork ([Panic0916/metroid-dread-apworld](https://github.com/Panic0916/metroid-dread-apworld), branch `kaihen-switch2`) runs Metroid Dread 2.1.0 with this world on a real Switch 2 through [kaiHEN](https://github.com/ouncebrew/kaihen) 20261201 or newer, from the game card or through [NX2 BreRun](https://github.com/byizmysh/nx2-brerun). Both were tested end to end: the game connects and items sync.

### What was wrong, and the fixes

| Problem | Cause | Fix |
|---|---|---|
| The Remote Lua module (`subsdk9`) could not hook the game | kaiHEN keeps the game's signed `main.npdm`, which does not allow the syscalls exlaunch uses to write code (`svcMapProcessMemory`), so a custom `main.npdm` is ignored | A kaiHEN build of open-dread-rando-exlaunch writes its hooks through kaiHEN's RO service (`WriteCode`, `AttachProcess`) instead ([source](https://github.com/Panic0916/open-dread-rando-exlaunch/tree/kaihen-switch2)). It ships as `exlaunch/deploy-kaihen/subsdk9` |
| A new save went back to the title screen (*level changes not found*) | The usual "romfs" output keeps changed level files loose and relies on the module's depackager to load them | The **kaiHEN (Switch 2)** output builds the changes into the game's `.pkg` files instead (pkg mode) |
| Crash at boot through BreRun | The module chose its hook offsets from the console's display version, which under BreRun is the donor game's, so 2.1.0 got 1.0.0 offsets | The module reads the version from `main`'s build ID |
| Client never connected to the game (`bootstrap chunk N has unbalanced quotes`) | The client's quote check did not understand Lua long strings, which the bootstrap uses to send `ap_min_life.lua` | The check skips long strings and comments (affects every platform, not only Switch 2) |
| The Hub kept its old screens after installing a new apworld | The Hub refreshed only the world files when the client script had moved | The Hub refreshes itself whenever the apworld changes |
| Not available | The OdrMap/OdrTip extras (map icons, loading-screen tips) need the custom module, whose source is not public | — |

### Install

1. Get `metroid_bread.apworld` built from this fork: from this fork's Releases if there is one, or build it by zipping the repository into a `metroid_bread/` folder, skipping what `.apignore` lists.
2. Close Archipelago and the Hub, replace `custom_worlds/metroid_bread.apworld`, and restart.
3. **Generate a new multiworld with this apworld.** It reads item placements from the seed's slot data; seeds made by older versions (1.8.6) cannot be patched and the client says so.
4. If the Hub offers an update from the original repository, decline it: that build has no kaiHEN support.

### Patch and play from the game card

1. **Dump your own game with its update**, as extracted RomFS. [KaiDump](https://github.com/BlafKing/KaiDump) does this on the console: choose "Game (base + update)" and the Extracted format. If it says only the base game will be dumped, update KaiDump or start kaiHEN through Dread. Use the dumped `romfs` folder as the Hub's **Source path**.
2. In the Hub's **Patch game** panel, choose **kaiHEN (Switch 2)** and pick an empty output folder on your PC.
3. Copy the output to the SD card (FTP, or [SW2Transfer](https://github.com/Rodpad/SW2Transfer), which cannot be reached while a game is running):
   - `contents/010093801237c000/romfs` and `contents/010093801237c000/exefs/subsdk9` → `sdmc:/kaihen/contents/010093801237c000/` (no `main.npdm`)
   - `exefs_patches/DreadRandovania` → `sdmc:/kaihen/exefs_patches/DreadRandovania`
4. Launch Dread normally (not holding R) and start a **new** save. In game, *Disconnected* means the module is running and waiting for the client.
5. In the Hub, set **Dread IP (Remote Lua)** to the Switch's IP address and connect. After a new patch of the same seed, reconnecting is enough; after a new seed, copy the new `romfs` again.

### Through NX2 BreRun (dump, no game card)

BreRun runs a Switch 1 dump in place of an installed Switch 1 game (the *donor*) through kaiHEN's LayeredFS. The same patch output works, installed differently.

**You need:**
- Metroid Dread **and its 2.1.0 update** dumped from your own console as NSP, NSZ or XCI (BreRun does not take KaiDump's NUP files for Switch 1 games), and your console's `prod.keys`.
- Dread's **RomFS, unpacked, with the update applied**, as the patcher's **Source path**. The ExeFS is not needed: BreRun prepares it from the NSP. Ways to get the RomFS:
  - **An emulator** that can extract game data, for example Ryujinx: add the game, install the 2.1.0 update, then right-click the game → **Extract Data → RomFS**. It uses the emulator's keys.
  - **KaiDump** if you also have the game card or an installed copy (see above).

  The folder you pick must contain `gui/`, `packs/` and `system/`.

**Steps:**

1. Put the dump in `sdmc:/Games/Switch1/`, with the update named after the base file plus `.update.nsp` (for example `Metroid Dread.nsp` and `Metroid Dread.nsp.update.nsp`), and `prod.keys` beside `nx2-brerun.nro`. Check that BreRun shows version 2.1.0, then launch it once unmodified, so BreRun prepares it in `sdmc:/nx2-brerun/native-switch/010093801237c000-<id>/`.
1. Patch in the Hub with **kaiHEN (Switch 2)** as above, using the RomFS as the Source path.
1. **Game files:** copy the patched `romfs` to `sdmc:/switch/nx2-brerun/contents/010093801237C000/mods/<name>/romfs/` and enable that mod pack in BreRun.
1. **Module:** BreRun records every file in the prepared `exefs/` (`.brerun-exefs-inventory-v1`, `.brerun-exefs-content-v1`) and refuses to launch if one changes, and it fills unused module slots with empty `.stub` files. Use `patcher/brerun_add_module.py`:
   1. Copy `info.txt`, both `.brerun-exefs-*` files and `exefs/` from the prepared folder to your PC, keeping the layout.
   2. Run `python patcher/brerun_add_module.py <that folder> --check`, then `python patcher/brerun_add_module.py <that folder> --module exlaunch/deploy-kaihen/subsdk9`.
   3. Copy back `exefs/subsdk9` and both `.brerun-exefs-*` files, and delete `exefs/subsdk9.stub` on the SD card.

   `--restore` undoes it. If BreRun re-imports or re-prepares the game, do it again.
1. **Donor:** Dread runs with the donor's permissions. The module needs `ldr:ro` and `bsd:u`, which Dread itself uses, so any donor BreRun does not warn about works. Tested with Super Mario RPG as the donor and **Service stand-in** on (saves on the card).
1. Launch from BreRun, start a new save, and connect as above.

The IPS patches stay in `sdmc:/kaihen/exefs_patches/DreadRandovania`; kaiHEN applies them by build ID however Dread starts. Dread's patch only changes `main`, and exlaunch finds the game's code at run time, so BreRun's module placement does not matter (unlike mods whose patches jump into their module at fixed distances). `--bake-ips` can build the patch into `main` instead, but Dread does not need it.

## Launch the client

Any of these:

1. **Archipelago Launcher** → **Metroid Bread Client**
2. Open an **`archipelago://`** room link → pick **Metroid Bread Client** when asked
3. **Direct Hub** (dev / extracted tree): run `dread-client-app/Launch_Dread_Client.bat`

### Hub Setup Wizard

If Node/npm/Hub are missing or Hub launch fails, a **Setup Wizard** opens in your **default browser** (local `http://127.0.0.1`):

- Checklist for Node, npm, Hub app, Electron, and Client Python
- **Install Node 24** / **Install Python 3.12** — downloads portable toolchains into `custom_worlds/_metroid_bread_runtime/tools/`
- **Fix / refresh Electron** — runs the existing npm/Electron repair path
- **Check for updates** — optional GitHub Releases apworld update (auto-download when available)
- **Launch Hub** when prerequisites are green
- **Just open Kivy version** — escape hatch to the Python client

Healthy Hub installs skip the wizard. Node.js **≥18** is required (Node **26** works; Hub pins `yauzl` ≥3.3.1 for Electron install — see [electron#51619](https://github.com/electron/electron/issues/51619)). Managed Node **24** remains available from the wizard. If the browser does not open, the launcher shows the local URL to paste.

First Hub launch may still install Electron deps via npm when needed.

If the room has a password, the URI/client may prompt you for it.

## Credits

This fork only adds Switch 2 support. The work it builds on belongs to these people and projects:

- **[Dummydud3](https://github.com/Dummydud3/metroid-dread-apworld)**: Metroid Bread, the Archipelago world, client Hub and patcher this fork is based on.
- **[Randovania](https://github.com/randovania)** and its contributors: [open-dread-rando](https://github.com/randovania/open-dread-rando) (the patcher), [open-dread-rando-exlaunch](https://github.com/randovania/open-dread-rando-exlaunch) (the Remote Lua module ported here), [mercury-engine-data-structures](https://github.com/randovania/mercury-engine-data-structures) (Dread's file formats) and Randovania's Dread logic and connector design.
- **[shadowninja108](https://github.com/shadowninja108/exlaunch)**: exlaunch, the code-injection framework under the Remote Lua module.
- **[Archipelago](https://github.com/ArchipelagoMW/Archipelago)**: the multiworld framework and the client core bundled in `ap_core`.
- **[ouncebrew](https://github.com/ouncebrew/kaihen)**: kaiHEN, including LayeredFS, IPS patching and the RO `WriteCode`/`AttachProcess` commands that make the Switch 2 port possible.
- **[byizmysh](https://github.com/byizmysh/nx2-brerun)**: NX2 BreRun, built on **[Olmectron](https://github.com/Olmectron)**'s nx2-relink and nx2-flow (including the service stand-in module).
- **[BlafKing](https://github.com/BlafKing/KaiDump)**: KaiDump, for dumping the game on a Switch 2.
- **[Rodpad](https://github.com/Rodpad/SW2Transfer)**: SW2Transfer, used to move files to and from the console while developing this.
- **[Panic0916](https://github.com/Panic0916/lumi-switch2-fix)**: the Switch 2 port, testing on real hardware, and the Luminescent Switch 2 fix whose BreRun approach (adding a module and updating BreRun's ExeFS records) this follows.

**Use of AI:** the Switch 2 changes in this fork (the kaiHEN port of the Remote Lua module, the kaiHEN output layout, the client and Hub fixes, the BreRun tool and this documentation) were written with Claude, Anthropic's AI assistant, working with Panic0916. Every change was tested on a real Switch 2 before release, but review it as you would any other contribution. The rest of the world is the original authors' work.

Metroid Dread is © Nintendo and MercurySteam. This project is unofficial and not affiliated with Nintendo, MercurySteam, or the projects above.
