# Metroid Bread for Archipelago

## Install the world

1. Get `metroid_bread.apworld`.
2. Copy it into Archipelago’s **`custom_worlds`** folder.
3. Restart Archipelago (Launcher / Generate).

The client Hub lives inside this world package (and inside the `.apworld`).

**Updates:** Hub (startup check + **Check for updates** in the Log toolbar) and the Hub Setup Wizard can download a newer `metroid_bread.apworld` from [GitHub Releases](https://github.com/Dummydud3/metroid-dread-apworld/releases) when remote `world_version` is ahead of local. You are always prompted before download. Builds from *before* this feature still need one manual install of a release that includes the updater.

## Generate / play

1. Add a YAML with `game: Metroid Bread` (or use the Archipelago host/YAML UI).
2. Generate as usual and host the multiworld.
3. Open the **Metroid Bread Client** (below), connect, patch, and play.

RemoteLua TCP details (listen vs connect, passive retry): see [docs/remote_lua_connection.md](docs/remote_lua_connection.md).

## Play on Switch 2 (kaiHEN)

Metroid Dread 2.1.0 runs this world on a real Switch 2 through [kaiHEN](https://github.com/ouncebrew/kaihen) (20261201 or newer).

1. **Dump your own game** with the update, as extracted RomFS. [KaiDump](https://github.com/BlafKing/KaiDump) does this on the console; choose "Game (base + update)" and the Extracted format. Use the dumped `romfs` folder as the Hub's **Source path**.
2. In the Hub's **Patch game** panel, choose **kaiHEN (Switch 2)** and pick an empty output folder on your PC. This mode builds the changes into the game's `.pkg` files and installs a kaiHEN build of the Remote Lua `subsdk9` ([source](https://github.com/Panic0916/open-dread-rando-exlaunch/tree/kaihen-switch2)).
3. Copy the output to the SD card (FTP or SW2Transfer):
   - `contents/010093801237C000/romfs` and `contents/010093801237C000/exefs/subsdk9` → `sdmc:/kaihen/contents/010093801237C000/`
   - `exefs_patches/DreadRandovania` → `sdmc:/kaihen/exefs_patches/DreadRandovania`
4. Launch Dread normally (not holding R) and start a **new** save.
5. In the Hub, set **Dread IP (Remote Lua)** to the Switch's IP address, then connect.

### Through NX2 BreRun (dump, no cartridge)

[NX2 BreRun](https://github.com/byizmysh/nx2-brerun) runs a Switch 1 dump in place of an installed Switch 1 game (the *donor*) through kaiHEN's LayeredFS, so the same files work with three changes:

- **Donor:** Dread runs with the donor's permissions. Pick a donor that BreRun does not warn about: Dread itself uses `ldr:ro` and `bsd:u`, which the Remote Lua module also needs. The game's own installed copy always works.
- **RomFS:** install the patched `romfs` folder as a mod pack, `sdmc:/switch/nx2-brerun/contents/010093801237c000/mods/<name>/romfs/` (or a mod set, **Y → LayeredFS settings → RomFS mod sets**), and enable it.
- **subsdk9:** BreRun records the prepared `exefs/` and refuses to launch if it changes, and fills unused module slots with empty `.stub` files. Launch the plain game once so BreRun prepares it, then add the module to the prepared folder, `sdmc:/nx2-brerun/native-switch/010093801237c000-<id>/`, with `patcher/brerun_add_module.py <prepared folder> --module exlaunch/deploy-kaihen/subsdk9`. It swaps `exefs/subsdk9.stub` for the module and rewrites BreRun's two ExeFS receipts the same way BreRun does (`--restore` undoes it). If BreRun re-imports or re-prepares the game, run it again.

The IPS patches stay in `sdmc:/kaihen/exefs_patches/DreadRandovania`; kaiHEN applies them by build ID however Dread starts. The kaiHEN `subsdk9` reads Dread's version from `main`'s build ID, because under BreRun the console reports the donor's version (older builds of it crashed there). Tested through BreRun with Super Mario RPG as the donor, Service stand-in on. Dread's patch only changes `main`, and exlaunch finds the game's code at run time, so the module addresses BreRun's loader uses do not matter (unlike mods whose patches jump into their module at fixed distances).

Not available on Switch 2 yet: the OdrMap/OdrTip extras (map icons, loading-screen tips), because their source is not public. Everything else, including the Archipelago connection and item sync, works.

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
