# MLB The Show 22 on PC

Play MLB The Show 22 (PS4, CUSA29733, version 1.00) on Windows PC. **Stable** offers offline Exhibition. **Beta** adds Diamond Dynasty against the computer.

The game runs on the native PS4 runtime used by Show 20 and Show 21, with a Vulkan renderer. This repository contains the engine patches, scripts and port notes. Game files are neither included nor provided.

## Set up with the launcher

1. Have your own legally obtained disc dump of MLB The Show 22 for PS4, title ID `CUSA29733`, base version 1.00, unpacked to a folder.
2. In a version of [The Show PC Launcher](https://github.com/ChronoRixun/show-pc-launcher) that offers Show 22, open the Show 22 tile and choose **Set up**. Select the folder containing `eboot.bin`, `PS4/`, `sce_module/` and `sce_sys/`.
3. If the game page offers **Download engine and server**, choose it. If the files are already downloaded, choose **Install engine and server**.

**Stable.** Choose **Play**. If the main menu shows a network error, press **OK**. Choose **Play Now > Exhibition**.

**Beta.** For Diamond Dynasty, update the launcher to the latest beta. In **Settings > Launcher**, set **Update channel** to **Beta**. Choose **Check for updates**, then **Update** and **Restart now** when offered.

On the Show 22 page, open **Manage updates**, select **Beta** and choose **Check for updates**. Choose **Download**, then **Update engine and server**. Press **Play** and open **Diamond Dynasty**.

## Known limits

- Both channels are for solo play.
- The first run compiles shaders, so the first loads take longer.
- 0.1.0 was tested with complete CPU-vs-CPU Exhibition games, from an empty and from a filled shader cache, on two PCs: AMD Ryzen 7 5700X with an NVIDIA GeForce RTX 5070 12 GB, and Intel Core i7-14700F with an NVIDIA GeForce RTX 5060 Ti 8 GB (median 51–60 FPS at 1280x720). 0.1.1 was tested on the RTX 5070 PC with a two-inning CPU-vs-CPU game and an 11-minute game on the GTX 10 shader path, forced on that card. 0.1.2 was tested on the RTX 5060 Ti PC with four one-inning CPU-vs-CPU games, 0.1.2 and 0.1.1 in turn, and a three-inning game of about 33 minutes. Other GPUs, including real GTX 10 cards, are untested.
- Play runs the base game (1.00).

## Build the engine

Use Windows 10 or 11 (64-bit), a Vulkan 1.3 GPU, Git and [MSYS2](https://www.msys2.org) with the CLANG64 toolchain. Install the packages listed under **Build** in the [pinned engine README](https://github.com/ChronoRixun/show24-pc/blob/f27ab5fc7a0e8a1f8b6026a00ca6161cfba7f090/README.md#build).

From the repository root in the **MSYS2 CLANG64** shell:

```bash
bash engine/build.sh
```

The script checks the revision in `engine/BASE`, applies `engine/patches/` in order and builds `engine/work/mlb_pc/out/bb-probe.exe`. To start that build directly with your game folder:

```bash
bash play/show22.sh /c/Games/CUSA29733
```

The direct start stores saves and shader caches in `play/data/`.

## Repository layout

- `engine/BASE` pins the engine source and tag.
- `engine/patches/` contains patches 0001–0015 from Show 20, the Show 21 graphics prerequisite (0016), the Show 22 changes (0017–0018), the shared game-title fix (0019), Show 22's persistent heap size (0020), and for 0.1.1: the texture size fix from Show 24 (0021–0023), BB_JOBS on Windows (0024), three fixes from the Show 20 port (0025–0027), the sweat surface fix (0028) and one more GTX 10 shader shape with its test build (0029–0030), and for 0.1.2: the depth-copy repair for cards without the D16+stencil depth format, such as the RTX 50 series (0031), the same rule in one header with its test (0032) and a log line when the repair runs (0033); and for 0.1.3-beta.1, safer saves: a save that exists but can't be read is never taken for a new one (0034), a save folder that can't be listed doesn't count as no saves (0035), an unreadable save stays closed until the next start (0036), the shader cache check (0037), the same for player files in download0 (0038), closing waits for a save being written (0039), retried and finished writes (0040) and a list to choose a save (0041).
- `engine/build.sh` fetches, patches and builds the engine.
- `play/show22.sh` starts a local build from an unpacked game folder.
- `docs/NOTES.md` describes the Show 22 changes and the open cold-cache issue.

## Credits and licence

ChronoRixun maintains the port. The engine builds on [bloodborne_pc](https://github.com/deadinside28/bloodborne_pc), Supermedo's Windows port and launcher work, and [shadPS4](https://github.com/shadps4-emu/shadPS4) for the Vulkan renderer and shader recompiler. See [LEGAL.md](LEGAL.md) for third-party credits and the disclaimer.

The scripts and documentation are under the [MIT licence](LICENSE). The engine patches are under [GPL-2.0-or-later](LICENSE-GPL-2.0), the licence of the pinned engine. The fetched engine and its dependencies retain their own licence and copyright notices.
