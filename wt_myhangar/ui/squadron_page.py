import datetime as dt
import math

from ..gamedata import BRANCHES, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .gi_setup import Adw, Gtk
from .widgets import Combo, Page, Rows, action_row, br_text, fmt, spin


class SquadronPage(Page):
    title = N_("Squadron vehicles")
    icon = "system-users-symbolic"
    needs_stats = True

    def __init__(self, ctx):
        super().__init__(ctx)
        cfg = ctx.state["squadron"]
        self.nation = Combo(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", lambda _k: self.refresh())
        self.add(tr("My activity"),
                 spin(tr("Squadron RP earned per week"), cfg["weekly"], 0, 10**6, 500, 0, self.set_weekly),
                 self.nation)
        self.remember("squadron", nation=self.nation)
        self.results = Rows()
        self.add(tr("Vehicles"), self.results, description=tr("Use the pencil to record your progress"))

    def set_weekly(self, value):
        self.ctx.state["squadron"]["weekly"] = value
        self.ctx.state.save()
        self.refresh()

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        mode = self.ctx.mode
        cfg = self.ctx.state["squadron"]
        vehicles = sorted((v for v in data.vehicles.values()
                           if v.kind == "squadron" and self.nation.key in ("", v.nation)),
                          key=lambda v: (-v.br[mode], v.name))
        self.results.fill([self.row(v, cfg, mode) for v in vehicles])

    def row(self, v, cfg, mode):
        """Une ligne fixe ; la saisie de la progression est dans une bulle."""
        score = self.ctx.scores.get(v.id)
        note = f" · meta {score:.0f}" if score is not None else ""
        bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER, css_classes=["compact"])
        eta = Gtk.Label(css_classes=["numeric", "caption"])

        form = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"],
                           width_request=340)
        button = Gtk.MenuButton(icon_name="document-edit-symbolic", valign=Gtk.Align.CENTER,
                                tooltip_text=tr("Record my progress"), popover=Gtk.Popover(child=form),
                                css_classes=["flat"])
        row = action_row(v.name, suffix=[bar, eta, button], vehicle=v)

        def update():
            done = cfg["progress"].get(v.id, 0)
            owned = v.id in self.ctx.state.owned
            left = 0 if owned else max(0, v.rp - done)
            bar.set_fraction(1 - left / v.rp if v.rp else 1)
            row.set_subtitle(f"{tr(NATIONS[v.nation])} · {tr(BRANCHES[v.branch])} · " + tr("Rank {rank}", rank=ROMAN[v.rank])
                             + f" · BR {br_text(v.br[mode])}{note} · "
                             + tr("{left} / {total} RP left", left=fmt(left), total=fmt(v.rp)))
            if not left:
                eta.set_label(tr("owned") if owned else tr("researched"))
            elif cfg["weekly"]:
                weeks = math.ceil(left / cfg["weekly"])
                date = dt.date.today() + dt.timedelta(weeks=min(weeks, 5200))
                eta.set_label(tr("{n} wk", n=weeks) + "\n" + date.strftime(tr("%d/%m/%Y")))
            else:
                eta.set_label("")

        def set_progress(value):
            cfg["progress"][v.id] = value
            self.ctx.state.save()
            update()

        def set_owned(switch_row, _param):
            self.ctx.state.set_owned(v.id, switch_row.get_active())
            update()

        form.append(spin(tr("RP already earned"), cfg["progress"].get(v.id, 0), 0, max(v.rp, 1), 1000, 0,
                         set_progress))
        owned_row = Adw.SwitchRow(title=tr("In my garage"), active=v.id in self.ctx.state.owned)
        owned_row.connect("notify::active", set_owned)
        form.append(owned_row)
        update()
        return row
