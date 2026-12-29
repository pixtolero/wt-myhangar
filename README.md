<p align="center">
  <img src="wt_myhangar/assets/icons/hicolor/scalable/apps/io.github.pixtolero.MyHangar.svg" alt="My Hangar icon" width="128" height="128">
</p>

<h1 align="center">My Hangar (<code>wt-myhangar</code>)</h1>

<p align="center"><b>Your replays, your garage and your mods in one native Linux app.</b></p>

An **unofficial** War Thunder companion built with GTK 4 / libadwaita (Python).
Not affiliated with Gaijin Entertainment. Licensed under the [MIT License](LICENSE).

- **Know how you really play.** Battle history and statistics computed from your own replays: results by map, game
  type, nation and vehicle, enemy vehicles you meet most, streaks, weekly recap. Nothing leaves your computer.
- **Plan what to research and play.** Cheapest research path to a vehicle, lineups suggested from what you own,
  BR changes after each update, nation balance, estimated dates of the next updates and sales.
- **Manage mods without touching files.** Install, update and uninstall sound mods, custom sights and localization
  mods; the files they replace are backed up, conflicts are detected, and uninstalling removes exactly what was added.

| | |
|---|---|
| [<img src="docs/screenshots/battle-history.png" width="400">](docs/screenshots/battle-history.png) | [<img src="docs/screenshots/roster.png" width="400">](docs/screenshots/roster.png) |
| [<img src="docs/screenshots/sound-mods.png" width="400">](docs/screenshots/sound-mods.png) | [<img src="docs/screenshots/grind-path.png" width="400">](docs/screenshots/grind-path.png) |

It runs on any Linux with GTK 4.12+ and libadwaita 1.5+ (GNOME, Steam Deck desktop mode…), in English, French,
German, Spanish, Italian and Russian. Packages (`.deb`, `.rpm`, Arch, Flatpak) are attached to each
[release](https://github.com/pixtolero/wt-myhangar/releases); see [Installation](#installation) below.

## Installation

Requirements: Python 3.10+, GTK 4.12+, libadwaita 1.5+ and PyGObject.

| Distribution | Packages |
|---|---|
| Fedora | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Ubuntu 24.04+ / Debian 13+ | `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 librsvg2-common` |
| Arch | `sudo pacman -S python-gobject python-cairo gtk4 libadwaita` |

### Packages (releases)

Each [release](https://github.com/pixtolero/wt-myhangar/releases) provides
ready-made packages:

| System | Install |
|---|---|
| Debian 13+ / Ubuntu 24.04+ | `sudo apt install ./wt-myhangar_<version>_all.deb` |
| Fedora | `sudo dnf install ./wt-myhangar-<version>-1.*.noarch.rpm` |
| Arch Linux | `sudo pacman -U wt-myhangar-<version>-1-any.pkg.tar.zst` (or build `packaging/PKGBUILD`) |
| Flatpak | `flatpak install --user ./wt-myhangar-<version>.flatpak` (GNOME 49 runtime; Flathub is used for the runtime) |
| NixOS / Nix | `nix run github:pixtolero/wt-myhangar` (flake), or add `packaging/package.nix` to your configuration |

<details>
<summary>Maintainers: publishing a release</summary>

Maintainers: in GitHub, **Actions → Release → Run workflow** with *publish* ticked,
or push a tag (`git tag v0.8.6 && git push origin v0.8.6`) and the
`Release` workflow tests, builds the packages and publishes the release. The tag
must match the version in `pyproject.toml`.

</details>

### System-wide (all users)

```sh
sudo make install                 # installs under /usr/local
sudo make PREFIX=/usr install     # or under /usr
sudo make uninstall               # remove it again (use the same PREFIX)
```

This installs the `wt-myhangar` command, the `.desktop` entry
(`io.github.pixtolero.MyHangar.desktop`), the icons and the licences.
Packagers can stage the files with `make DESTDIR=/tmp/pkg PREFIX=/usr install`.

### Single user, or straight from the sources

```sh
./run.sh        # run without installing
./install.sh    # add it to your own application menu (~/.local/share)
make test       # run the unit tests
```

On first launch about 40 MB of game data is downloaded. After that the app uses
its cache (`~/.cache/wt-myhangar`) and keeps working offline for anything
already loaded. Your garage and trackers are stored in
`~/.local/share/wt-myhangar/state.json`.

## Tabs

| Tab | What it does |
|---|---|
| Home | Next update and sales, BR changes, current grind, mod updates, what is new in the app |
| Grind | Cheapest RP path to a vehicle, rank prerequisites included; battles, hours, end date; clickable tree to enter your garage; a **Compare** view puts two goals side by side; the RP you enter are logged (one point per day) and plotted against the planned pace |
| My garage | Import the vehicles you played from your replays, remove them |
| Nation Balance | Share of each tech tree you own by nation, branch and rank; trees to strengthen and the next vehicle to research |
| Matchmaking | BR delta (top of the match − your lineup) from your replays, with statistics and the number of players above your BR |
| Battle History | Your battles filtered by nation, BR, result, map, game type and vehicle; per-map, per-type and per-lineup statistics, most seen enemy vehicles, place in the match, squad and team-strength results, streaks, game sessions, a period filter (dates or since a game update), results by time of day and weekday, CSV export |
| Roster | Suggests or draws at random lineups (nation, branch, top BR, slots, vehicle type and sources, optional aircraft in combined battles) from your owned vehicles; save and manage lineups; vehicles in no lineup |
| Sound Mods, Localization, Sights | Switch the sound mods (`enable_mod`) and localization mods (`testLocalization`) settings in the game's `config.blk`, and list recommended sound, language and sight mods from a JSON file. Mods can be installed, updated and uninstalled from the app: localization mods from GitHub (one at a time, with language packages to choose), sound and sight packs from their WT Live post (several at once, a pack that would overwrite another's files is refused); replaced game files are backed up and restored on uninstall |
| BR changes | BR changes between game versions, for all, your or your lineup vehicles, with a "seen" mark and the lineups that now exceed 1.0 BR |
| Statistics | K/D and win rate by mode, branch, nation and vehicle (with a period filter and a "most losses" ranking), with charts over time, computed from your replays (there is no official profile: Gaijin has no public API) |
| Comparator | Two vehicles side by side (tanks, aircraft, helicopters, ships): speed, mass, base armour, rate of fire, plus a penetration calculator (game tables, HEAT, DeMarre, Lanz-Odermatt) — an estimate without ricochet or composite armour |
| Squad finder | Writes an announcement (nation, BR, mode, time, language) to paste into Discord or the in-game chat |
| Planner | Event and battle pass tracking: points per day, ahead or behind schedule |
| Farming | Ranking by RP/h or net SL/h |
| Squadron vehicles | Progress and expected unlock date from your activity |
| Meta Rating | Score out of 100 against vehicles within BR ± 1.0 |
| BR HeatMap | Nation strength by BR bracket |
| Bombing Calculator | Bombs per base and loadouts per aircraft |
| Predictions | Release windows for the 5 major updates per year, estimated dates of the next sales, official news |

The Arcade / Realistic / Simulator selector at the top applies to the calculations.

## Screenshots

| | |
|---|---|
| **Grind — path**<br>[<img src="docs/screenshots/grind-path.png" width="400">](docs/screenshots/grind-path.png) | **Grind — tree and garage**<br>[<img src="docs/screenshots/grind-tree.png" width="400">](docs/screenshots/grind-tree.png) |
| **My garage**<br>[<img src="docs/screenshots/garage.png" width="400">](docs/screenshots/garage.png) | **Roster**<br>[<img src="docs/screenshots/roster.png" width="400">](docs/screenshots/roster.png) |
| **Squadron vehicles**<br>[<img src="docs/screenshots/squadron.png" width="400">](docs/screenshots/squadron.png) | **Planner**<br>[<img src="docs/screenshots/planner.png" width="400">](docs/screenshots/planner.png) |
| **Matchmaking**<br>[<img src="docs/screenshots/matchmaking.png" width="400">](docs/screenshots/matchmaking.png) | **Statistics**<br>[<img src="docs/screenshots/statistics.png" width="400">](docs/screenshots/statistics.png) |
| **Comparator**<br>[<img src="docs/screenshots/comparator.png" width="400">](docs/screenshots/comparator.png) | **Meta Rating**<br>[<img src="docs/screenshots/meta-rating.png" width="400">](docs/screenshots/meta-rating.png) |
| **BR HeatMap**<br>[<img src="docs/screenshots/br-heatmap.png" width="400">](docs/screenshots/br-heatmap.png) | **Predictions**<br>[<img src="docs/screenshots/predictions.png" width="400">](docs/screenshots/predictions.png) |
| **Squad finder**<br>[<img src="docs/screenshots/squad-finder.png" width="400">](docs/screenshots/squad-finder.png) | **Farming**<br>[<img src="docs/screenshots/farming.png" width="400">](docs/screenshots/farming.png) |
| **Bombing Calculator**<br>[<img src="docs/screenshots/bombing.png" width="400">](docs/screenshots/bombing.png) | **Nation Balance**<br>[<img src="docs/screenshots/nation-balance.png" width="400">](docs/screenshots/nation-balance.png) |
| **BR changes**<br>[<img src="docs/screenshots/br-changes.png" width="400">](docs/screenshots/br-changes.png) | **Battle History**<br>[<img src="docs/screenshots/battle-history.png" width="400">](docs/screenshots/battle-history.png) |
| **Sound Mods**<br>[<img src="docs/screenshots/sound-mods.png" width="400">](docs/screenshots/sound-mods.png) | **Localization**<br>[<img src="docs/screenshots/localization.png" width="400">](docs/screenshots/localization.png) |
| **Sights**<br>[<img src="docs/screenshots/sights.png" width="400">](docs/screenshots/sights.png) | **Home**<br>[<img src="docs/screenshots/home.png" width="400">](docs/screenshots/home.png) |

## Backup

Main menu → **Export my data…** saves your garage, lineups, trackers and
calculation settings in one JSON file; **Import my data…** loads it back on
another computer (with an **Undo** button). Language, accent colour and
notification settings stay local to each machine.

## Background mode and tray icon

In **Preferences → Background** you can keep My Hangar running when you close the window: the
window is only hidden, so desktop notifications, update checks and the automatic replay scan continue. Launch the app
again, or click a notification, to bring the window back; **Quit** (Ctrl+Q) really stops it.
Two more options need that mode:

- **Show a tray icon**: a monochrome (symbolic) icon with *Open My Hangar* and *Quit*, using the
  StatusNotifierItem protocol. KDE Plasma shows it natively; GNOME needs the AppIndicator extension.
- **Start at login**: writes an XDG autostart entry that runs `wt-myhangar --background`
  (hidden). Not available in the Flatpak, which cannot write to the host's autostart folder.

## Update check

At startup and every six hours, My Hangar asks the GitHub API for the latest release of
this project. If a newer version exists, a banner offers the download page and, when the
window is not focused, a desktop notification is sent once per version. Nothing is
downloaded or installed automatically (install the new package yourself). You can turn
the check off in Preferences, or run it by hand with **Check for updates** in the main menu.

## Importing replays

**My garage → Choose…**, then pick the game's `Replays` folder (common Steam
locations are detected automatically). Only replays recorded by the game are
read; vehicle test drives are ignored. Squadmate IDs and names are not stored
by default. To enable **Regular squadmates**, turn on the corresponding option
in **Preferences → Replays**; they then remain only in the local replay cache.
Turning the option off or clicking **Delete** purges the cached identities.
The reader is adapted from
[WTACRP](https://github.com/ShioUmiusi/WTACRP) (MIT, see
`wt_myhangar/assets/WTACRP-LICENSE.txt`).

## Language

The app is in English by default. Main menu → **Preferences** lets you choose
French, Italian, German, Spanish or Russian. Translations live in
`wt_myhangar/assets/i18n/`.

## Thumbnails and display

Thumbnails come from the War Thunder Vehicles API. They load gradually the first
time (the API limits the request rate), then stay cached. The tree is under
**Grind → Tree and garage**; Shift + scroll wheel scrolls horizontally.

The launchers use GTK's OpenGL renderer. To try Vulkan:
`GSK_RENDERER=vulkan wt-myhangar`.

If the app hangs or crashes, the terminal shows the offending line (`Timeout`
or `Fatal Python error`).

## Reading the results

- **Grind time**: an estimate. RP per battle are community averages; enter your
  own for a better result. It assumes you play your highest-rank vehicle.
- **Meta Rating**: this project's own formula (win rate and frags per spawn,
  weighted by role). It does not give the same scores as WT META Center.
- **Predictions**: an extrapolation of past dates (gszabi99's spreadsheet), not
  an announcement. News comes from warthunder.com and is kept in our own JSON;
  `python3 tools/update_news.py` adds new items to the bundled file (untested
  against the live site). `tools/import_updates.py` regenerates `updates.json`
  from a CSV export of the spreadsheet.
  The app also reads the news to notice, by itself, a release (title with the update name and
  "is out", or a changelog for the version) and the first devblog of the next update (the first
  news at least 10 days after the last release that names "the <Name> Update"). Dates in
  `updates.json` always win, and the detection is cautious: it prefers finding nothing to being wrong.

- **Planner**: the list of events comes from `wt_myhangar/assets/planner.json` in this
  repository (read online, cached for an hour, the copy bundled with the app is the offline
  fallback). To add an event, edit that file on GitHub: no new release is needed.
  A `planner.json` in your data folder overrides entries by `id`.

## Data sources

| Source | Used for | Licence |
|---|---|---|
| [War-Thunder-Datamine](https://github.com/gszabi99/War-Thunder-Datamine) | tree, costs, BR, names, version history | game content, property of Gaijin |
| [wt-bombing-calculator](https://github.com/PablitoEssasito/wt-bombing-calculator) | bombs, bases, loadouts (from LEGION's Loadouts) | MIT, © Pawel Adamkiewicz |
| [WT META Center](https://github.com/Ultra119/WTMETACenter) (Ultra119) | monthly statistics for Meta Rating | [AGPL-3.0](https://github.com/Ultra119/WTMETACenter?tab=AGPL-3.0-1-ov-file) |
| [wt-data-project.data](https://github.com/ControlNet/wt-data-project.data) (ControlNet) | daily Thunderskill statistics for BR HeatMap (ground and air) | [AGPL-3.0](https://github.com/ControlNet/wt-data-project.data/blob/master/LICENSE) |
| [War Thunder Vehicles API](https://github.com/Sgambe33/WarThunder-Vehicles-API) | thumbnails | code GPL-3.0; images are Gaijin's property |
| [Calendar of sales by gszabi99 and r/Warthunder](https://www.reddit.com/r/Warthunder/comments/1sztsow/war_thunder_calendar_of_sales_2026/) | past sale dates and offers (Predictions, "Next sales"), file `assets/sales.json` | licence not stated |
| [WT spreadsheet by gszabi99 – Updates](https://docs.google.com/spreadsheets/d/1tLfjD1qd828sre0NWrgO5snCdnZOvCyF4cRG2AQ6EGo) | update release dates (Predictions windows), file `assets/updates.json` | licence not stated |
| [ThunderAPI](https://thunderapi.mahoyoshino.hu/) (unofficial, optional) | dev server version only (Predictions), no account, nothing about you is sent | licence not stated |
| [warthunder.com](https://warthunder.com/en/news/) | official news (title, date, link), file `assets/news.json` | Gaijin content |

No code from these projects is copied. Data from WT META Center, wt-data-project
and the datamine is read at run time; the spreadsheet data is copied into
`assets/updates.json`.

Thank you to all of these projects and their authors for sharing their work.

## See also

[WT Datamines Auto Analyzer](https://github.com/pixtolero/wt-datamines-auto-analyzer)
is another project by the author, for anyone who wants more information from
the datamine. It is also linked from the Predictions tab.

## Licence

My Hangar is released under the [MIT License](LICENSE). War Thunder and its
content belong to Gaijin Entertainment; this project is not endorsed by them.
