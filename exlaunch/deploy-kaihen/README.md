# kaiHEN (Switch 2) subsdk9

`subsdk9` here is open-dread-rando-exlaunch built for kaiHEN, the Switch 2
homebrew environment. The patcher installs it when the Hub's output layout is
**kaiHEN (Switch 2)**.

- Source: https://github.com/Panic0916/open-dread-rando-exlaunch (branch `kaihen-switch2`)
- Game: Metroid Dread 2.1.0
- Needs kaiHEN 20261201 or newer (for RO's `WriteCode` and `AttachProcess` commands).
- Reads the game version from `main`'s build ID, so it also works when a launcher
  such as NX2 BreRun runs Dread in place of another installed game.

kaiHEN keeps the game's signed `main.npdm`, which does not allow the syscalls
upstream exlaunch uses to patch code (`svcMapProcessMemory` and friends). This
build sends its hook writes to kaiHEN's RO service instead. It has Remote Lua
(the Archipelago connection) but not the Metroid Bread OdrMap/OdrTip extras,
whose source is not public; the client and scripts already treat those as
optional.

Do not ship a `main.npdm` with it: kaiHEN ignores one whose permissions differ
from the game's.
