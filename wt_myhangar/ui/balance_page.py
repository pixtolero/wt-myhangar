from ..core import balance
from ..gamedata import BRANCHES, NATIONS, ROMAN
from ..i18n import N_, options, tr
from .widgets import Combo, Page, Rows, Tiles, action_row, fmt
from .gi_setup import Gtk


def bar(share: float) -> Gtk.LevelBar:
    result = Gtk.LevelBar(min_value=0, max_value=100, value=share, width_request=120, valign=Gtk.Align.CENTER)
    for offset in ("low", "high", "full"):
        result.remove_offset_value(offset)
    return result


def line(part: dict) -> str:
    text = tr("{owned} of {total} vehicles", owned=part["owned"], total=part["total"])
    if part["top_rank"]:
        text += " · " + tr("highest rank: {rank}", rank=ROMAN[part["top_rank"]])
    return text


class BalancePage(Page):
    title = N_("Nation Balance")
    icon = "mark-location-symbolic"
    uses_mode = False           # n'utilise pas le mode de jeu de l'en-tête

    def __init__(self, ctx):
        super().__init__(ctx)
        self.branch = Combo(tr("Branch"), [("", tr("All")), *options(BRANCHES)], "", lambda _k: self.refresh())
        self.add(tr("Garage balance"), self.branch,
                 description=tr("Share of each tech tree you own. Premium, squadron and event vehicles are not counted."))
        self.tiles = Tiles()
        self.add(tr("Overview"), self.tiles)
        self.nations, self.focus, self.detail = Rows(), Rows(), Rows()
        self.add(tr("Nations"), self.nations)
        self.focus_group = self.add(tr("To strengthen"), self.focus,
                                    description=tr("Trees you have started but that lag behind the others."))
        self.nation = Combo(tr("Nation"), [("", tr("All")), *options(NATIONS)], "", lambda _k: self.refresh())
        self.add(tr("By rank"), self.nation, self.detail)
        self.remember("balance", branch=self.branch, nation=self.nation)

    def refresh(self):
        data = self.ctx.data
        if not data:
            return
        owned = self.ctx.state.owned
        branch = self.branch.key or ""
        rows = balance.by_nation(data, owned, branch)
        everything = balance.coverage(balance.tree_vehicles(data, "", branch), owned)
        started = [n for n, c in rows if c["owned"]]
        best = rows[0] if rows and rows[0][1]["owned"] else None
        self.tiles.fill([(tr("tree vehicles owned"), fmt(everything["owned"])),
                         (tr("of the tech trees"), f"{everything['share']:.0f} %"),
                         (tr("nations started"), f"{len(started)} / {len(rows)}"),
                         (tr("most developed"), tr(NATIONS[best[0]]) if best else "—")])

        self.nations.fill(action_row(tr(NATIONS[n]), line(c), [bar(c["share"]), f"{c['share']:.0f} %"])
                          for n, c in rows)

        weak = balance.to_strengthen(data, owned, 4) if not branch else [
            (n, branch, c) for n, c in sorted(rows, key=lambda i: i[1]["share"]) if c["owned"]][:4]
        out = []
        for nation, part_branch, part in weak:
            step = balance.next_step(data, owned, nation, part_branch)
            hint = tr("Next: {name}", name=step.name) if step else tr("Nothing left to research.")
            out.append(action_row(f"{tr(NATIONS[nation])} · {tr(BRANCHES[part_branch])}",
                                  line(part) + "\n" + hint, [bar(part["share"]), f"{part['share']:.0f} %"],
                                  vehicle=step))
        self.focus.fill(out, tr("Nothing to strengthen yet: research a few vehicles first."))

        nation = self.nation.key or ""
        self.detail.fill((action_row(tr("Rank {rank}", rank=ROMAN[rank]), line(c),
                                     [bar(c["share"]), f"{c['share']:.0f} %"])
                          for rank, c in balance.by_rank(data, owned, nation, branch)),
                         tr("No results."))
