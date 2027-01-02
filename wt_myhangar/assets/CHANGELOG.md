# Changelog

All notable changes to My Hangar are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/) while the project is below 1.0
(minor versions may add features and change behaviour).

## [Unreleased]

## [0.18.0] - 2027-01-02

### Added
- Planner: battle pass calculator for the current season (Steel Fury): level reached, date of each reward, task points
  needed per day, days you can skip and Golden Eagle cost of the missing levels. Rules from
  [WT Battle Pass Helper](https://github.com/PablitoEssasito/wt-battlepass-helper), after Gardnem6's tool.

### Fixed
- Changing the language in the preferences no longer fails once the game data is loaded.

## [0.17.1] - 2026-12-30

### Added
- Preferences: text size (100, 115 or 130 %).
- "Show more" button under the long lists (My garage, Meta Rating, Farming, Statistics, Matchmaking, Predictions news,
  BR HeatMap details) instead of a fixed cut-off.

### Fixed
- Narrow windows: the progress bars of the Home and Statistics rows no longer squeeze the vehicle names into one
  letter per line.

## [0.17.0] - 2026-12-30

### Added
- Loading screen with animated placeholder rows while the game data is prepared.
- Statistics: win rate bars by nation and by vehicle.
- High contrast: with the system setting on, the BR HeatMap, progress bars, charts and silhouettes get stronger lines.
- Keyboard shortcuts: Ctrl+1 to 9 open the tabs in sidebar order, Ctrl+Page Up/Down move to the previous or next one,
  and Ctrl+? (or the main menu) lists them all.
- Screen readers: icon buttons, the BR HeatMap cells and the Statistics charts now have a name.

### Changed
- French translation: the app now addresses you with "vous" everywhere, and uses "lineup" consistently.

## [0.16.0] - 2026-12-29

### Added
- Ctrl+K (or the magnifier in the header) searches a vehicle from any tab and opens its sheet.
- Home tab: next update and sales, BR changes to review, current grind, mod updates and what is new in the
  installed version.
- Setup assistant at the first launch (also in the main menu): language, game mode, game folder and garage.
- Vehicle sheet: clicking a vehicle row in any tab opens its battle ratings, costs, community averages (including
  the battles needed to earn back its Silver Lion price), with buttons to add it to the garage or compare it.
- Predictions: when ThunderAPI reports a dev server version newer than the current game version, it is shown next
  to the estimates.

### Changed
- A vehicle without a thumbnail (offline, for instance) shows a silhouette of its type instead of a blank space,
  and the Bombing Calculator has its own icon.
- Style sheet: rules GTK rejected or nothing used are gone, so the app starts without CSS warnings.
- Farming: the filters fit on one line, so the ranking is visible at once.
- The filters of the tabs are remembered from one session to the next.
- Sidebar: categories can be folded, and the star in the header pins a tab to a "Favourites" section at the top.
- BR HeatMap: a colour scale from orange to blue, readable with red-green colour blindness, and a legend whose
  colours highlight the matching cells on hover.

### Fixed
- Squadron vehicles and Planner: the progress bars were invisible.

## [0.15.0] - 2026-12-27

### Added
- Localization: SCAM (duhchuy) and War Thunder Historical Accuracy Tweaks join the recommended mods, installable
  from the app like the others. A mod of `mods.json` can set `"prerelease": true` to be offered from GitHub
  pre-releases (WTHAT only publishes betas).
- Sound Mods: install, update and uninstall the recommended packs straight from their WT Live post (file, version
  and date read from WT Live, whose API is unofficial: any failure is shown as "could not be checked" and nothing
  else is affected). Several packs can be installed together; one that would overwrite the files of another is
  refused before anything is written, each pack has its own manifest in the data folder, and uninstalling removes
  exactly its files and puts back the ones it replaced. `enable_mod` is switched on at the first install. A
  notification announces an update of an installed pack (same preference as for localization mods).
- Sights: install, update and uninstall sight packs from their WT Live post into
  `~/.config/WarThunder/Saves/<account>/production/UserSights` (several accounts: "Next account" button). A
  `UserSights` folder in the archive is used as is, vehicle folders and `all_tanks` are kept, and loose `.blk`
  sights go into `all_tanks`. The Flatpak gets access to `~/.config/WarThunder`.
- Mods list: IFN1, DESIGNATE and Girls und Panzer names (localization), a universal tank sight and USSR
  rank VII-VIII sights (sights), all installable from their WT Live post. Localization mods installed from WT Live
  also notice a replaced file, and a file that is not a zip archive (7z, rar) is reported instead of failing.
- OPEX and its four crew voice packs are installed from the direct zip files of the author's site
  (opex-sound-mod.com) instead of WT Live; the version comes from the file name and updates are detected from the
  file's HTTP headers (a `download` field in `mods.json`, https only).

## [0.14.1] - 2026-12-27

### Added
- Localization: War Tinder's Historical Localization Mod language packages (Mandarin, Russian, Japanese, Hebrew,
  full ammunition names…) can be chosen when installing: a window lists the packages offered by the release, with
  a search field, and selects or deselects the packages that depend on each other. Each package is copied as its
  own folder into `lang`, the choice is remembered for updates, and a "Packages…" button changes it later.
  Dependencies between packages come from the optional `requires` field of `mods.json`.

## [0.14.0] - 2026-12-27

### Added
- Predictions: a "Next sales" group estimates when the recurring sales (Victory in Europe Day, D-Day bundles,
  Summer, Anniversary, Thanksgiving / Black Friday, New Year) will start, in game and in the store, with a range
  and a confidence level, and shows the last offer. Estimates come from the dates of past years
  (community calendar of sales), not from an official announcement; add your own `sales.json` in the data
  folder to complete it.
- Localization: install, update and uninstall a mod published on GitHub (War Tinder's Historical Localization
  Mod, THCD) from the app. The latest release is looked up on GitHub, its language files are copied into the
  game's `lang` folder, the files they replace are backed up first, and a manifest records what was written so
  that uninstalling removes exactly that, keeps aside files you edited and puts the originals back. Archive paths
  that would leave the `lang` folder are refused, and the game must be closed. Mods in `mods.json` get an optional
  `github` (owner/repo), `folder` and `asset` field.
- Notification when a newer version of the installed localization mod is published (preference "Mod update reminders").
- Reminder notification three days before an expected sale (preference "Sale reminders").

## [0.13.3] - 2026-12-26

### Changed
- Replays: caches left by older versions (which could hold squadmate names saved before the option existed) are
  now deleted at startup, also when the squadmates option is on.

## [0.13.2] - 2026-12-25

### Removed
- Crates: removed the crates simulator tab (used invented probabilities and in-memory history, producing misleading data).

## [0.13.1] - 2026-12-25

### Changed
- Crates: default crate updated to match the Snowman event crate composition (60,000 SL price, reward categories:
  vehicles, decorations, decals, camouflages, profile icons, Silver Lions, consumables).

## [0.13.0] - 2026-12-25

### Added
- Crates: new tab to simulate Silver Lion crate openings with configurable probabilities, statistics, expected value
  calculation and opening history.
- Grind: new Overview view showing the total RP and Silver Lions cost to research every vehicle in a tech tree, with
  a per-rank breakdown.

## [0.12.0] - 2026-12-25

### Added
- Battle History: rich table view with expandable battle details, showing per-battle statistics (K/D, score, place,
  kills by category, captures, damage) in a card-based layout.
- Battle History: modernized design with status badges (victory/defeat), filter chips and improved visual hierarchy.

### Changed
- Battle History: replaced the plain list of battles with a structured table view inspired by community tools.

## [0.11.0] - 2026-12-25

### Added
- Bombing calculator: identifies game-generated aircraft and sheet weapon substitutions; splittable payloads are fitted
  to their pylons with air-to-air missile selection and hardpoint load, exclusion and dependency warnings.

### Changed
- Bombing calculator: select the schedule matching the match BR, redistribute payloads when conditions change, and show
  setup warnings, estimated damage and the data version.

## [0.10.5] - 2026-12-25

### Added
- Replays: optional local storage of squadmate IDs and names for **Regular squadmates**, with a purge action when the
  option is disabled or **Delete** is clicked.

### Changed
- Replay and game-data caches are validated and stale entries are pruned; HTTP and thumbnail downloads have size limits.
- Asynchronous data loads and replay scans ignore stale results after a folder or preference change.
- Backup imports recursively validate and normalize nested garage, lineup, tracker and calculation sections.
- The game mode selector (Arcade / Realistic / Simulator) is hidden on the tabs that do not use it: the Mods tabs
  (mods apply to every mode), Nation Balance, Planner, Predictions and Squad finder (which has its own game mode).

## [0.10.4] - 2026-12-22

### Added
- New "Mods" category with three tabs. Sound Mods and Localization find the game folder (Steam, Steam Flatpak
  or your own choice), read `config.blk` and switch `enable_mod` (sound block) or `testLocalization` (debug
  block) on or off, keeping a copy of the file next to it and refusing to write while the game is running;
  they also report the `sound/mod` or `lang` folder. Sights lists sight packs (no setting is needed).
  Each tab lists recommended mods from `mods.json` (OPEX Overhaul, RCSM, PHMM; War Tinder's Historical
  Localization Mod, THCD; a realistic and historical sight pack). Add or replace entries with your own
  `mods.json` in the data folder, including extra `config` keys a mod needs.
  Mods that replace the same files (OPEX and RCSM, War Tinder's mod and THCD) show a warning.
  Four OPEX crew voice packs (Russian, US, French, German) are listed too. Mods carry tags (voice, music,
  realistic, historical…) shown on each entry, with a tag filter above the list.

### Changed
- The Flatpak can now write to the Steam game folders (it only read them before), which the Mods tabs need to
  change `config.blk`.
- The monochrome (symbolic) icon used by the tray is redrawn: a thinner hangar arch and a larger aircraft, so it
  stays readable at 16 to 24 px.

## [0.10.3] - 2026-12-20

### Added
- BR changes tab: the app keeps a snapshot of every BR and compares it with each new game version. It lists
  the vehicles whose BR changed in the selected game mode (old and new BR, raised or lowered), filtered on all
  vehicles, your vehicles or the vehicles of your lineups, with a "seen" mark per vehicle and for the whole
  list. Saved lineups that contain a changed vehicle are listed first when their spread now exceeds 1.0 BR.
  Changes you have not marked as seen carry over to the next version. A message tells you when a new version
  changed BRs.
- Roster: "Roll a vehicle" and "Roll a lineup" draw at random, within the BR range and 1.0 BR spread, among the
  owned vehicles (and tree vehicles you do not own if you ask for them), with a vehicle type filter.
- Roster: choose the vehicle sources (tech tree, premium, event / gift, squadron) used by suggestions and draws.
- Roster: "Owned, in no lineup" lists the vehicles you own that are in none of your saved lineups, for the
  selected nation and branch, those never seen in your replays first.
- Roster: "Include aircraft (combined battles)" adds aircraft to ground and naval lineups at their ground or
  naval battle BR (read from the game data; the game gives none for arcade ground battles, which then use the
  air BR). At most one aircraft per 4 slots; saved lineups remember it and their spread uses that BR.

### Changed
- The game data cache is rebuilt once to read the aircraft battle BRs.

## [0.10.2] - 2026-12-20

### Added
- Battle History: a "Reset filters" button, and the filters and sort are remembered between sessions.
- Battle History: sort the battle list (newest, oldest, highest score, best place, most kills, biggest
  uptier, most players above your BR).
- Matchmaking: players above your BR. Each replay gives every player's rank, so the app counts how many
  players have a higher BR than you (an estimate when a replay lists only some of the players), with the
  average, the share of battles with nobody above, results by number of players above, and the number on
  each recent battle.

- Replay scan report: under the replay folder, how many files were read and how many were set aside and why
  (no results, test drives, not valid, unreadable), with a details dialog that names the unreadable files.

### Changed
- The replay cache is rebuilt once to read the players' ranks and to record why a file was set aside.

## [0.10.1] - 2026-12-20

### Added
- Battle History, from data already in your replays: your place by score among all players and your share of
  your team's score; kills by type (air, ground, naval, bots), assists, zone captures, damage awards, missiles
  evaded, shells intercepted and team kills; results alone or in a squad of 2 or 3+, and with regular
  squadmates; results when your team is weaker, equal or stronger than the enemy (average economic rank).
  Place, squad size and kill types are also in the CSV export.
- Battle History: results by exact lineup (the same set of vehicles, whatever the slot order), a Lineup
  filter, and a way to rename a lineup. A lineup saved in the Roster with the same vehicles lends its name.
  Unlike a per-vehicle breakdown these figures are reliable, since the replay lists the whole lineup. Lineup
  names are part of the backup.
- Battle History: the vehicles most present in enemy lineups (share of the enemy lineups containing each one,
  with the share among your team-mates' lineups and whether you own it) and the enemy nations. It follows the
  filters, so it can be read for one BR, mode or nation. Needs at least 20 enemy lineups. Only vehicles are
  kept from other players, never their names. A replay gives lineups, not the vehicle driven: this is
  presence, not encounters.
- Battle History: game sessions (battles starting less than 90 minutes apart, computed on all your battles so
  filters do not split them): number, battles per session, length, results by the battle's rank in its session
  (to spot a drop after a few hours) and the recent sessions.
- Battle History: Period filter (last 7 or 30 days, since one of the last game updates, or custom dates).
  The whole page follows it, so you can see the effect of a patch on your matchmaking.
- Automatic replay scan (Preferences > Replays, on by default): every 2.5 minutes the app takes a quick look at
  the replay folder and, only when it changed, reads the new replays, shows "N new battles read" and redraws
  the open battle tab. It also runs in background mode.

### Changed
- The replay cache is rebuilt once to read the new fields. Names of squadmates are kept only in that
  local cache.

## [0.10.0] - 2026-12-19

### Added
- Battle History: game type (domination, conquest, battle) read from the replay, with its own filter and
  breakdown; best and worst map, and a warning for maps where you win 35 % or less (at least 5 battles);
  winning and losing streaks; results by time of day and by day of week; export of the filtered battles
  as a CSV file.
- Weekly recap (Preferences, on by default): on Sundays, a notification with your last 7 days (battles,
  win rate, K/D, most played map, RP logged in Grind). "Show now" previews it. It is sent the first time
  the app is running on a Sunday, once per week.
- Battle History tab: every battle read from your replays, filtered by nation, branch, game mode, BR,
  result, map and vehicle (the vehicle filter means "in your lineup": replays do not say which vehicle
  was driven), with totals and a per-map breakdown (win rate, kills/deaths, score, BR spread).
- Nation Balance tab: share of each tech tree you own by nation, branch and rank, the trees you started
  but that lag behind, and the next vehicle to research in each.

### Changed
- Replays now record the map and the game type (read from the replay header). The replay cache is rebuilt once.

## [0.9.0] - 2026-12-18

### Changed
- The application id is now `io.github.pixtolero.MyHangar` (desktop file, icons, AppStream
  metadata, Flatpak manifest): it matches the developer's GitHub account, as Flathub expects.
  Settings and data are unaffected, but a user who already installed an earlier version should
  remove the old desktop entry if their launcher shows two icons.
- Preferences use `Adw.PreferencesDialog` (libadwaita 1.5 or newer is now required) with groups
  Appearance, Notifications and Updates. Changing the language rebuilds the window and reopens
  the preferences already translated, instead of closing them.

### Added
- Background mode (Preferences): closing the window hides it and keeps notifications and update
  checks running; an optional tray icon (StatusNotifierItem, monochrome symbolic icon) with an
  Open/Quit menu; optional start at login (`wt-myhangar --background`). New "Quit" entry in the menu.
- Matchmaking: charts of the average BR played and of the average BR spread over time (moving average
  over the last 20 battles), like the charts of the Statistics tab.
- AppStream metadata (`data/io.github.pixtolero.MyHangar.metainfo.xml`): description, screenshots
  and releases for GNOME Software, KDE Discover and Flathub; installed by `make install` and
  included in the RPM. A test keeps its first release in sync with the version.
- Preferences: colour scheme (system, light, dark) and a "Check now" button for application updates.
- Roster: a welcome page when you own no vehicle and have no saved lineup yet (import from
  your replays, open the Grind tree, or look at suggestions anyway), like Statistics and Matchmaking.
- Grind: a "Compare" view puts two goals side by side (vehicles, RP, Silver Lions, battles, hours,
  finish date and the difference), each with its own nation, branch and vehicle.
- Grind: the RP you enter on the target vehicle are logged (one point per day) and plotted over
  time, with a dotted line for the plan at your pace. The chart also supports a planned curve now.
- Predictions: releases and the first devblog of the next update are now detected
  automatically from the official news (cautious heuristics, based on the update name quoted
  in the titles), with a notification; dates already in `updates.json` always take priority.
- Update check: the app asks GitHub for the latest release (at startup, then every six hours),
  shows a banner with a download button and sends a desktop notification once per version.
  "Check for updates" in the main menu runs it by hand; a preference turns it off.
- Predictions: estimated date range of the next first devblog (and a tile for it), computed
  from the devblog dates of previous years; once the devblog is out, its date is shown.

## [0.8.7] - 2026-12-18

### Added
- Planner: New Year's Action Movie event (18 Dec 2026 to 7 Jan 2027, 10 marks).
- GitHub Actions workflow `CI`: runs the unit tests (with and without a display) and a
  Debian package build on every push to `main` and every pull request.
- README: screenshots of the 15 views (`docs/screenshots/`).

### Changed
- Planner: events and battle passes are now read from `planner.json` in the project
  repository (cached for an hour, the bundled copy is the offline fallback), so new events
  appear without updating the app. Your own `planner.json` still has the last word.

### Fixed
- RPM build: the spec file had an unclosed macro on its first line, which made `rpmbuild` fail.

## [0.8.6] - 2026-12-17

### Added
- GitHub Actions workflow `Release`: on a `v*` tag it runs the tests, builds a
  Debian/Ubuntu `.deb`, a Fedora `.rpm`, an Arch Linux package and a Flatpak
  bundle, checks the Nix flake, then publishes a GitHub release with notes taken from this file.
- Packaging files: `packaging/build-deb.sh`, `wt-myhangar.spec`, `PKGBUILD`,
  `package.nix`, the Flatpak manifest and `flake.nix`.
- `make COMPILE=no` skips byte-compiled files (used by the packages).

### Fixed
- The unit tests crashed (segmentation fault) on machines with GTK but no display, such
  as the CI runner; the interface test is now skipped without a display.

### Removed
- The README note about contacting the data authors before publishing.

## [0.8.5] - 2026-12-17

### Fixed
- Bombing Calculator: the "My sortie" group is now "My aircraft" (the English
  label looked like a French word); translations updated.
- Removed an unused data file whose description was written in French.
- Translation audit: no French text remains in the English interface or in the
  Italian, German, Spanish and Russian catalogs.

## [0.8.4] - 2026-12-17

### Changed
- Update 2.63 "Spectre 35" is recorded as released (16 December 2026, assumed
  from the usual Wednesday release day) in `assets/updates.json`. The
  Predictions tab now estimates 2.65 to 2.73.

## [0.8.3] - 2026-12-17

### Added
- Statistics: **Period** filter (all time, last 7, 30 or 90 days) applied to the
  whole page.
- Statistics: **By vehicle** group with battles, win rate, K/D and losses, and
  sorting by most played, most losses, lowest or best win rate, or best K/D.
  Rankings by rate or K/D need at least 3 battles. A battle counts for every
  vehicle taken into it, because replays do not say which one was used.
- **Backup**: main menu entries *Export my data…* and *Import my data…* save and
  restore the garage, lineups, trackers and calculation settings in one JSON
  file, with an Undo toast after an import. Language, accent colour and
  notification settings stay local.

## [0.8.2] - 2026-12-17

### Added
- Comparator: **Difference (B − A)** column, green when B is better, red when it
  is worse, grey when there is no better direction.
- Comparator: **Copy as text** (aligned table in a code block, ready for Discord
  or a forum) and **Save as image…** (PNG at twice the screen size).

### Fixed
- Differences are computed from the displayed (rounded) values, so a table no
  longer shows "=" next to 14 and 15.

## [0.8.1] - 2026-12-17

### Added
- **Notifications**: the app checks the official news 8 seconds after start and
  every 30 minutes. A badge on the Predictions tab counts unseen items, and a
  desktop notification is sent when the window is in the background.
- Notification and toast when a news item moves the estimated date of the next
  update. The first run does not flag existing history.
- Preferences: **Desktop notifications** switch.

## [0.8.0] - 2026-12-17

### Added
- War Thunder orange accent colour, with light and dark variants.
- Preferences: **Accent colour** (War Thunder orange or system).

## [0.7.9] - 2026-12-17

### Changed
- Statistics charts follow the accent colour and the light or dark theme, with a
  light area under the curve, a hover guide and a tooltip showing the date and
  value. Gaps in the data now break the line.

## [0.7.8] - 2026-12-17

### Added
- Toasts with **Undo** after removing a vehicle from the garage, a lineup or a
  tracker; confirmation toasts after saving a lineup, adding vehicles from
  replays and copying a squad announcement.

### Changed
- About dialog uses `Adw.AboutDialog` on libadwaita 1.5 and later (MIT licence
  shown), with a fallback to the older window.

## [0.7.7] - 2026-12-16

### Changed
- Adaptive layout: the window no longer reserves the width of the widest tab,
  and the minimum width is 400 px. Comparator columns stack, Planner and Farming
  rows and the Grind tree filters wrap, progress bars are narrower.
- The refresh button is hidden in the narrow layout; **Refresh data** is in the
  main menu (Ctrl+R or F5).

## [0.7.6] - 2026-12-16

### Added
- Sidebar grouped into **Progression**, **Analysis**, **Community** and
  **Tools**, with tab search (magnifier button or Ctrl+F; Enter opens the first
  match).

## [0.7.5] - 2026-12-16

### Added
- Welcome pages for Statistics and Matchmaking when no battle has been read:
  no folder, empty folder, scan error and reading in progress, each with the
  relevant action.

### Fixed
- A widget was attached to two parents, which produced GTK warnings.

## [0.7.4] - 2026-12-16

### Added
- Predictions: a "Want more details?" entry linking to the author's other
  project, WT Datamines Auto Analyzer.

## [0.7.3] - 2026-12-16

### Added
- New application icon (hangar with an aircraft) and a symbolic variant, shipped
  inside the package so it shows even without installing.
- `Makefile` for a system-wide install (`PREFIX`, `DESTDIR`, `uninstall`,
  `test`), a launcher script, a complete `.desktop` file with translated
  comments, and the MIT `LICENSE`.

### Changed
- README rewritten in English, with a courtesy note about the data sources.

## [0.7.2] - 2026-12-16

### Added
- **Roster** tab: suggests a lineup from a nation, branch, top BR and number of
  slots, using owned vehicles first (optionally tree vehicles you do not own),
  with a maximum spread of 1.0 BR. Lineups can be named, saved, listed and
  deleted.

## [0.7.1] - 2026-12

### Added
- Statistics: filter by branch (ground, naval, aviation).

## [0.7.0] - 2026-12

### Added
- Predictions rebuilt on our own data: release windows for the five yearly
  major updates (March, June, September, November, December) computed from
  `assets/updates.json`, plus official news kept in `assets/news.json` and
  refreshed from warthunder.com (`tools/update_news.py`).
- Grind: enter the RP already earned on the target vehicle.
- Matchmaking: colours from green (top of the match) to red (full uptier).
- Planner: own JSON data with Battle Pass Season XXV "Steel Fury".
- BR HeatMap: daily Thunderskill data from wt-data-project.
- Meta Rating: credit and licence links for WT META Center.
- New tabs: Statistics (from replays), Comparator (with penetration
  calculator) and Squad finder (announcement to copy).

### Removed
- Distance calculator and Maps tabs.

## Earlier versions (0.1 to 0.6)

### Added
- Libadwaita application with the tabs Grind, Planner, Farming, Squadron
  vehicles, Meta Rating, BR HeatMap, Bombing Calculator and Predictions.
- Vehicle tree with thumbnails from the War Thunder Vehicles API; owned
  vehicles imported from `.wrpl` replays.
- Matchmaking tab showing the BR delta from your replays.
- English by default with French, Italian, German, Spanish and Russian
  translations (Preferences).

### Fixed
- Freezes, truncated vehicle tree and a crash on the squadron card.
