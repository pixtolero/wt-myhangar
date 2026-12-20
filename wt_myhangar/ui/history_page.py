import datetime as dt
from pathlib import Path

from ..core import habits, history, lineups, matchmaking, opponents, sessions, standing
from ..gamedata import MODES, NATIONS, br_from_economic
from ..i18n import N_, options, tr
from .gi_setup import Adw, GLib, Gtk
from .matchmaking_page import BRANCHES, STATUS, coloured, level, percent
from .replay_page import ReplayPage
from .predict_page import releases
from .widgets import Combo, Rows, Tiles, action_row, br_text, fmt

PAGE_SIZE = 40
LINEUPS_SHOWN = 10
KINDS = {"domination": N_("Domination"), "conquest": N_("Conquest"), "battle": N_("Battle"), "other": N_("Other")}
SLOTS = {"night": N_("Night (0–6 h)"), "morning": N_("Morning (6–12 h)"), "afternoon": N_("Afternoon (12–18 h)"),
         "evening": N_("Evening (18–24 h)")}
WEEKDAYS = (N_("Monday"), N_("Tuesday"), N_("Wednesday"), N_("Thursday"), N_("Friday"), N_("Saturday"),
            N_("Sunday"))
STRENGTH = {"weaker": N_("Your team is weaker"), "even": N_("Teams about equal"),
            "stronger": N_("Your team is stronger")}
SQUAD = {1: N_("Alone"), 2: N_("Squad of 2"), 3: N_("Squad of 3 or more")}
COMBAT = (("air", N_("air kills")), ("ground", N_("ground kills")), ("naval", N_("naval kills")),
          ("bots", N_("bot kills")), ("assists", N_("assists")), ("captures", N_("zone captures")),
          ("zone_damage", N_("zone damage")), ("award_damage", N_("damage awards")),
          ("evades", N_("missiles evaded")), ("intercepts", N_("shells intercepted")),
          ("team_kills", N_("team kills")))
SORTS = {"newest": N_("Newest first"), "oldest": N_("Oldest first"), "score": N_("Highest score"),
         "place": N_("Best place"), "kills": N_("Most kills"), "spread": N_("Biggest uptier"),
         "above": N_("Most players above your BR")}
RESULTS = {"success": N_("Victory"), "fail": N_("Defeat"), "other": N_("No result")}


class HistoryPage(ReplayPage):
    title = N_("Battle History")
    icon = "document-open-recent-symbolic"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.limit = PAGE_SIZE

        self.quiet = False                      # vrai pendant une réinitialisation : un seul redessin à la fin
        saved = ctx.state["history_filters"]
        # Filtres dont la liste de choix dépend des replays : leur valeur mémorisée est rétablie au premier dessin.
        self.wanted = {name: saved.get(name, "") for name in ("period", "br", "map", "lineup", "vehicle")}

        def changed(_key):
            if self.quiet:
                return
            self.limit = PAGE_SIZE
            self.save_filters()
            self.draw()

        everything = ("", tr("All"))
        self.period = Combo(tr("Period"), [everything], "",
                            lambda key: (self.update_period(key), changed(key)))
        self.start = Adw.EntryRow(title=tr("From (YYYY-MM-DD)"), show_apply_button=True, text=saved.get("start", ""))
        self.end = Adw.EntryRow(title=tr("To (YYYY-MM-DD)"), show_apply_button=True, text=saved.get("end", ""))
        for entry in (self.start, self.end):
            entry.set_visible(False)
            entry.connect("apply", lambda _e: changed(""))
        self.nation = Combo(tr("Nation"), [everything, *options(NATIONS)], saved.get("nation", ""), changed)
        self.branch = Combo(tr("Branch"), [everything, *options(BRANCHES)], saved.get("branch", ""), changed)
        self.mode = Combo(tr("Game mode"), [everything, *((str(i), tr(m)) for i, m in enumerate(MODES))],
                          saved.get("mode", ""), changed)
        self.br = Combo(tr("BR"), [everything], "", changed)
        self.result = Combo(tr("Result"), [everything, *options(RESULTS)], saved.get("result", ""), changed)
        self.map = Combo(tr("Map"), [everything], "", changed, search=True)
        self.kind = Combo(tr("Game type"), [everything, *options(KINDS)], saved.get("kind", ""), changed)
        self.lineup = Combo(tr("Lineup"), [everything], "", changed, search=True)
        self.vehicle = Combo(tr("Vehicle"), [everything], "", changed, search=True)
        self.sort = Combo(tr("Sort by"), options(SORTS), saved.get("sort") if saved.get("sort") in SORTS else "newest",
                          changed)
        self.reset = Gtk.Button(label=tr("Reset filters"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        self.reset.connect("clicked", lambda _b: self.reset_filters())
        self.add(tr("My battles"), self.folder_row, self.account)
        self.filters = self.add(tr("Filters"), self.period, self.start, self.end, self.nation, self.branch, self.mode,
                                self.br, self.result, self.map, self.kind, self.lineup, self.vehicle,
                                description=tr("The replay lists your whole lineup, not the vehicle you drove: "
                                               "the vehicle filter keeps the battles where it was in your lineup."))
        self.note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        self.tiles = Tiles()
        self.add(tr("Overview"), self.note, self.tiles)
        self.maps, self.kinds, self.battles = Rows(), Rows(), Rows()
        self.map_note = Gtk.Label(wrap=True, xalign=0, margin_top=8, css_classes=["dim-label"])
        self.streak_tiles, self.slots, self.days = Tiles(), Rows(), Rows()
        self.place_tiles, self.combat_tiles = Tiles(), Tiles()
        self.squads, self.mates, self.strength, self.lineup_rows = Rows(), Rows(), Rows(), Rows()
        self.enemy_rows, self.enemy_nations = Rows(), Rows()
        self.session_tiles, self.stages, self.recent = Tiles(), Rows(), Rows()
        self.enemy_note = Gtk.Label(wrap=True, xalign=0, margin_top=8, css_classes=["dim-label"])
        self.more = Gtk.Button(label=tr("Show more"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        self.more.connect("clicked", self.show_more)
        self.maps_group = self.add(tr("By map"), self.maps,
                                   description=tr("Maps are named after their file in the replay."))
        self.maps_group.add(self.map_note)
        self.kinds_group = self.add(tr("By game type"), self.kinds)
        self.enemy_group = self.add(
            tr("Most seen enemy vehicles"), self.enemy_rows,
            description=tr("Share of the enemy lineups that contain the vehicle. A replay lists whole lineups, not "
                           "the vehicle each player drove, so this is presence, not encounters."))
        self.enemy_group.add(self.enemy_note)
        self.nations_group = self.add(tr("Enemy nations"), self.enemy_nations)
        self.habit_groups = [
            self.add(tr("Sessions"), self.session_tiles,
                     description=tr("A session is a series of battles that start less than 90 minutes apart. Its length runs from the first battle's start to the last battle's start.")),
            self.add(tr("During a session"), self.stages,
                     description=tr("Results by the battle's rank in its session: do you play worse after a few hours?")),
            self.add(tr("Recent sessions"), self.recent),
            self.add(tr("By lineup"), self.lineup_rows,
                     description=tr("Results for the exact same set of vehicles. The replay gives your whole lineup, so "
                                    "these figures are reliable, unlike a per-vehicle breakdown. Swapping one vehicle "
                                    "makes a new lineup.")),
            self.add(tr("Standing in the match"), self.place_tiles,
                     description=tr("Your place by score among all players of the battle, and your share of your team's score.")),
            self.add(tr("Kills and objectives"), self.combat_tiles, description=tr("Average per battle.")),
            self.add(tr("Alone or in a squad"), self.squads,
                     description=tr("Squads formed by the game count as well as the ones you made.")),
            self.add(tr("Regular squadmates"), self.mates,
                     description=tr("Players you were squadded with in at least {n} battles.", n=standing.REGULAR_MIN)),
            self.add(tr("Team strength"), self.strength,
                     description=tr("Average rank of your team compared with the enemy team; 1 rank is about 0.33 BR. "
                                    "Only counted when enough players are known.")),
            self.add(tr("Streaks"), self.streak_tiles),
            self.add(tr("By time of day"), self.slots, description=tr("Your local time, at the start of the battle.")),
            self.add(tr("By day of week"), self.days)]
        self.filters.add(self.reset)
        self.list_group = self.add(tr("Battles"), self.sort, self.battles)
        export = Gtk.Button(label=tr("Export as CSV…"), halign=Gtk.Align.CENTER, css_classes=["pill"])
        export.connect("clicked", lambda _b: self.export_csv())
        self.list_group.add(export)
        self.shown = []
        self.list_group.add(self.more)

    @staticmethod
    def summary_row(title, part):
        text = (tr("battles: {n}", n=part["battles"]) + " · " + tr("win rate {rate}", rate=percent(part["win_rate"]))
                + " · " + tr("kills {kills} · deaths {deaths} · score {score}", kills=f"{part['kills']:.1f}",
                             deaths=f"{part['deaths']:.1f}", score=fmt(part["score"])))
        return action_row(title, text, [coloured(f"+{part['spread']:.2f}", level(part["spread"]))])

    def draw_lineups(self, shown, named, saved):
        data, rows = self.ctx.data, []
        for key, part in lineups.rows(shown)[:LINEUPS_SHOWN]:
            row = self.summary_row(lineups.label(data, key, named, saved), part)
            row.set_subtitle(row.get_subtitle() + "\n" + lineups.members(data, key))
            rename = Gtk.Button(icon_name="document-edit-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                                tooltip_text=tr("Rename this lineup"))
            rename.connect("clicked", lambda _b, k=key: self.rename(k))
            only = Gtk.Button(label=tr("Show"), valign=Gtk.Align.CENTER)
            only.connect("clicked", lambda _b, k=key: self.lineup.select(k))
            row.add_prefix(rename)
            row.add_suffix(only)
            rows.append(row)
        self.lineup_rows.fill(rows, tr("The replays of these battles do not list a lineup."))

    @staticmethod
    def duration(seconds: float) -> str:
        minutes = round(seconds / 60)
        return f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min"

    def draw_sessions(self, shown, everything):
        tags = sessions.tag(everything)
        total = sessions.overview(shown, tags)
        self.session_tiles.fill([] if not total["count"] else [
            (tr("sessions"), str(total["count"])), (tr("battles per session"), f"{total['average']:.1f}"),
            (tr("most battles in a session"), str(total["most"])),
            (tr("average length"), self.duration(total["typical"])),
            (tr("longest session"), self.duration(total["longest"]))])
        rows = []
        for (low, high), part in sessions.by_stage(shown, tags):
            title = tr("Battle {n}", n=low) if low == high else (
                tr("Battle {low} to {high}", low=low, high=high) if high < 100 else tr("Battle {n} and later", n=low))
            rows.append(self.summary_row(title, part))
        self.stages.fill(rows, tr("Not enough battles yet: each step needs at least {n}.", n=sessions.MIN_STAGE))
        recent = []
        for _number, part in sessions.groups(shown, tags)[:8]:
            start = dt.datetime.fromtimestamp(part[0]["time"])
            end = dt.datetime.fromtimestamp(part[-1]["time"])
            summary = matchmaking.summary(part)
            title = start.strftime(tr("%d/%m/%Y, %H:%M")) + " → " + end.strftime("%H:%M")
            row = self.summary_row(title, summary)
            row.set_subtitle((tr("{n} battles", n=len(part)) if len(part) > 1 else tr("1 battle")) + " · " + row.get_subtitle().replace(
                tr("battles: {n}", n=summary["battles"]) + " · ", ""))
            recent.append(row)
        self.recent.fill(recent)

    def draw_enemies(self, shown):
        data, owned = self.ctx.data, self.ctx.state.owned
        total = opponents.observed(shown)
        rows = []
        for vehicle, enemy, ally in opponents.most_seen(shown):
            v = data.vehicles.get(vehicle)
            if not v:
                continue
            mode = self.ctx.mode
            parts = [tr(NATIONS[v.nation]) if v.nation in NATIONS else v.nation, f"BR {br_text(v.br[mode])}"]
            if ally >= 0.5:
                parts.append(tr("in {rate} of your team-mates' lineups", rate=f"{ally:.0f} %"))
            if vehicle in owned:
                parts.append(tr("you own it"))
            text = " · ".join(parts)
            rows.append(action_row(v.name, text, [f"{enemy:.0f} %"], vehicle=v))
        self.enemy_rows.fill(rows, tr("Not enough enemy lineups yet: at least {n} are needed.", n=opponents.MIN_LINEUPS))
        self.enemy_note.set_label(tr("Based on {n} enemy lineups.", n=total))
        self.enemy_nations.fill((action_row(tr(NATIONS[nation]) if nation in NATIONS else nation, "",
                                            [f"{rate:.0f} %"])
                                 for nation, rate in opponents.by_nation(data, shown)),
                                tr("Not enough enemy lineups yet: at least {n} are needed.", n=opponents.MIN_LINEUPS))

    def rename(self, key):
        data, state = self.ctx.data, self.ctx.state
        entry = Gtk.Entry(text=state["lineup_names"].get(key, ""), activates_default=True,
                          placeholder_text=lineups.label(data, key, {}, state["lineups"]))
        dialog = Adw.AlertDialog(heading=tr("Rename this lineup"), body=lineups.members(data, key), extra_child=entry)
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("save", tr("Save"))
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")

        def answered(_dialog, response):
            if response != "save":
                return
            names = dict(state["lineup_names"])
            name = entry.get_text().strip()
            if name:
                names[key] = name
            else:
                names.pop(key, None)
            state["lineup_names"] = names
            self.draw()
        dialog.connect("response", answered)
        dialog.present(self.get_root())

    def export_csv(self):
        if not self.shown:
            return
        dialog = Gtk.FileDialog(title=tr("Export as CSV…"),
                                initial_name=f"battles-{dt.date.today().isoformat()}.csv")

        def finished(_dialog, result):
            try:
                path = dialog.save_finish(result).get_path()
                Path(path).write_text(history.to_csv(self.ctx.data, self.shown), encoding="utf-8", newline="")
            except GLib.Error:
                return
            except OSError:
                self.toast(tr("Could not write the file"))
                return
            self.toast(tr("{n} battles exported", n=len(self.shown)))
        dialog.save(self.get_root(), None, finished)

    def show_more(self, _button):
        self.limit += PAGE_SIZE
        self.draw()

    def filter_values(self) -> dict:
        values = {name: getattr(self, name).key or "" for name in
                  ("period", "nation", "branch", "mode", "br", "result", "map", "kind", "lineup", "vehicle", "sort")}
        return {**values, "start": self.start.get_text(), "end": self.end.get_text()}

    def save_filters(self):
        self.ctx.state["history_filters"] = self.filter_values()

    def reset_filters(self):
        """Remet tous les filtres sur « Tout » (le tri est conservé) et ne redessine qu'une fois."""
        self.quiet = True
        try:
            for combo in (self.period, self.nation, self.branch, self.mode, self.br, self.result, self.map,
                          self.kind, self.lineup, self.vehicle):
                combo.select("")
            for entry in (self.start, self.end):
                entry.set_text("")
            self.update_period("")
        finally:
            self.quiet = False
        self.limit = PAGE_SIZE
        self.save_filters()
        self.draw()

    def update_period(self, key):
        for entry in (self.start, self.end):
            entry.set_visible(key == "custom")

    def period_items(self):
        items = [("7d", tr("Last 7 days")), ("30d", tr("Last 30 days"))]
        for release in history.released(releases(), dt.date.today()):
            name = f" {release['name']}" if release.get("name") else ""
            items.append((f"update:{release['version']}",
                          tr("Since update {version}{name} ({date})", version=release["version"], name=name,
                             date=release["release"])))
        return [*items, ("custom", tr("Custom dates…"))]

    def refill(self, combo, items, keep):
        combo.set_items([("", tr("All")), *items], keep)

    def draw(self):
        self.draw_folder()
        data = self.ctx.data
        battles = self.account_battles()
        if self.show_empty(battles):
            return
        wanted, self.wanted = self.wanted, {}
        self.refill(self.period, self.period_items(), self.period.key or wanted.get("period"))
        self.update_period(self.period.key)
        since, until = history.period(self.period.key, releases(), dt.date.today(),
                                      self.start.get_text(), self.end.get_text())
        for entry in (self.start, self.end):
            invalid = bool(entry.get_text().strip()) and history.parse_day(entry.get_text()) is None
            (entry.add_css_class if invalid else entry.remove_css_class)("error")
        self.refill(self.br, [(str(b), f"BR {br_text(b)}") for b in history.brs(battles)],
                    self.br.key or wanted.get("br"))
        self.refill(self.map, [(m, history.map_name(m)) for m, _n in sorted(history.maps_in(battles).items(),
                                                                             key=lambda i: history.map_name(i[0]))],
                    self.map.key or wanted.get("map"))
        owned = history.vehicles_in(battles)
        names = sorted(((v, data.vehicles[v].name) for v in owned if v in data.vehicles), key=lambda i: i[1].lower())
        self.refill(self.vehicle, names, self.vehicle.key or wanted.get("vehicle"))
        named, saved = self.ctx.state["lineup_names"], self.ctx.state["lineups"]
        self.refill(self.lineup, [(key, f"{lineups.label(data, key, named, saved)} ({part['battles']})")
                                  for key, part in lineups.rows(battles)], self.lineup.key or wanted.get("lineup"))

        shown = history.select(data, battles, self.nation.key, self.branch.key,
                               int(self.mode.key) if self.mode.key else None,
                               float(self.br.key) if self.br.key else None,
                               self.result.key, self.vehicle.key, self.map.key, self.kind.key, self.lineup.key, since, until)
        self.shown = shown
        for group in (self.maps_group, self.kinds_group, self.list_group, self.enemy_group, self.nations_group,
                      *self.habit_groups):
            group.set_visible(bool(shown))
        self.tiles.set_visible(bool(shown))
        self.note.set_visible(not shown)
        if not shown:
            self.note.set_label(tr("No battle matches these filters."))
            return
        self.note.set_label("")

        total = matchmaking.summary(shown)
        self.tiles.fill([(tr("battles"), fmt(total["battles"])), (tr("win rate"), percent(total["win_rate"])),
                         (tr("kills / deaths"), "—" if total["kd"] is None else f"{total['kd']:.2f}"),
                         (tr("average score"), fmt(total["score"])),
                         (tr("average spread"), f"+{total['spread']:.2f}", level(total["spread"]))])

        rows = [self.summary_row(history.map_name(name), part) for name, part in history.by_map(shown)]
        self.maps.fill(rows, tr("The replays of these battles do not name their map."))

        best, worst = history.map_extremes(shown)
        notes = []
        if best:
            notes.append(tr("Best map: {name} ({rate} wins over {n} battles).", name=history.map_name(best[0]),
                            rate=percent(best[1]["win_rate"]), n=best[1]["battles"]))
            notes.append(tr("Worst map: {name} ({rate} wins over {n} battles).", name=history.map_name(worst[0]),
                            rate=percent(worst[1]["win_rate"]), n=worst[1]["battles"]))
        for name, part in history.weak_maps(shown)[:3]:
            notes.append(tr("You win only {rate} of your battles on {name} ({n} battles).",
                            rate=percent(part["win_rate"]), name=history.map_name(name), n=part["battles"]))
        if not notes:
            notes.append(tr("A map needs at least {n} battles to be ranked.", n=history.MIN_MAP_BATTLES))
        self.map_note.set_label("\n".join(notes))

        self.kinds.fill(self.summary_row(tr(KINDS.get(kind, N_("Other"))), part) for kind, part in history.by_kind(shown))

        self.draw_sessions(shown, battles)
        self.draw_lineups(shown, named, saved)
        self.draw_enemies(shown)
        place = standing.placement(shown)
        if place["battles"]:
            self.place_tiles.fill([(tr("average place"), f"{place['place']:.1f} / {place['players']:.0f}"),
                                   (tr("average place in % of players (lower is better)"), f"{place['top_pct']:.0f} %"),
                                   (tr("best place"), str(place["best"])),
                                   (tr("top 3 of your team"), f"{place['team_top3']:.0f} %"),
                                   (tr("first of your team"), f"{place['team_first']:.0f} %"),
                                   (tr("share of team score"), f"{place['share']:.1f} %")])
        else:
            self.place_tiles.fill([])
        average = standing.combat(shown)
        self.combat_tiles.fill([(tr(label), (fmt(average[key]) if average[key] >= 100 else f"{average[key]:.1f}")) for key, label in COMBAT if average.get(key)])
        self.squads.fill((self.summary_row(tr(SQUAD[size]), part) for size, part in standing.squad_split(shown)))
        self.mates.fill((self.summary_row(name, part) for name, part in standing.regulars(shown)),
                        tr("No squadmate played with you often enough yet."))
        self.strength.fill((self.summary_row(tr(STRENGTH[key]), part) for key, part in standing.by_strength(shown)),
                           tr("Too few players are known in these replays."))

        run = habits.streaks(shown)
        current = tr("wins in a row") if run["current_kind"] == "success" else tr("defeats in a row")
        self.streak_tiles.fill([(current, str(run["current"]), "mm-0" if run["current_kind"] == "success" else "mm-3"),
                                (tr("best winning streak"), str(run["wins"]), "mm-0"),
                                (tr("worst losing streak"), str(run["losses"]), "mm-3")])
        self.slots.fill(self.summary_row(tr(SLOTS[key]), part) for key, part in habits.by_slot(shown))
        self.days.fill(self.summary_row(tr(WEEKDAYS[day]), part) for day, part in habits.by_weekday(shown))

        rows = []
        for battle in history.sort(shown, self.sort.key)[:self.limit]:
            when = dt.datetime.fromtimestamp(battle["time"]).strftime(tr("%d/%m/%Y, %H:%M"))
            lineup = ", ".join(data.vehicles[v].name for v in battle["vehicles"] if v in data.vehicles)
            place = history.map_name(battle.get("map", ""))
            title = (f"{place + ' · ' if place else ''}BR {br_text(br_from_economic(battle['mine']))} → "
                     f"{br_text(br_from_economic(battle['top']))} · {tr(STATUS.get(battle['status'], N_('No result')))}")
            text = when + " · " + tr(MODES[battle["mode"]]) if battle["mode"] is not None else when
            above = matchmaking.above_count(battle)
            if above:
                text += " · " + tr("{n} players above your BR", n=above)
            if battle.get("place"):
                text += " · " + tr("place {place} of {players}", place=battle["place"], players=battle["players"])
            text += " · " + tr("kills {kills} · deaths {deaths} · score {score}", kills=battle["kills"],
                               deaths=battle["deaths"], score=fmt(battle["score"]))
            spread = matchmaking.spread(battle)
            rows.append(action_row(title, f"{text}\n{lineup}", [coloured(f"+{spread:.1f}", level(spread))]))
        self.battles.fill(rows)
        self.more.set_visible(len(shown) > self.limit)
