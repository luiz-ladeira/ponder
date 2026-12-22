"""Builds site_map_current_2026-12-21.svg: the audited map of the app as it is now.

Reuses the Fig class and the collision check from build_maps.py (same folder).
Usage: python build_audit_map.py <outdir>
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
exec((HERE / "build_maps.py").read_text(encoding="utf-8").split("def build(proposed)")[0])


def planned(f, name, pts):
    """Dashed dark line: planned in PLAN_uncertainty_statements.md, not built."""
    f.edges.append((name, pts, False))
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    f.add(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="2 3" '
          f'marker-end="url(#aen)" stroke-linejoin="round"/>')


def legend(f, y):
    x = 12
    for k, t in (("C", "Inside the console (left panel)"), ("F", "Workspace page (own header, Menu button)")):
        kk = KIND[k]
        f.add(f'<circle cx="{x+9}" cy="{y}" r="8.5" fill="{kk["col"]}"/>')
        f.add(f'<text x="{x+9}" y="{y+4.2}" font-size="11.5" fill="#fff" font-weight="bold" text-anchor="middle" {FONT}>{k}</text>')
        f.add(f'<text x="{x+24}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>{escape(t)}</text>')
        x += 24 + len(t) * 6.6 + 22
    f.add(f'<path d="M{x},{y} L{x+30},{y}" stroke="{EDGE}" stroke-width="1.3" marker-end="url(#aeg)"/>')
    f.add(f'<text x="{x+38}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>link</text>')
    x += 80
    f.add(f'<path d="M{x},{y} L{x+30},{y}" stroke="{INK}" stroke-width="2" stroke-dasharray="2 3" marker-end="url(#aen)"/>')
    f.add(f'<text x="{x+38}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>planned</text>')
    x += 100
    f.add(f'<path d="M{x},{y} L{x+26},{y}" stroke="{RED}" stroke-width="1.3" stroke-dasharray="5 4"/>')
    f.add(f'<path d="M{x+30},{y-4} l8,8 m0,-8 l-8,8" stroke="{RED}" stroke-width="2" fill="none"/>')
    f.add(f'<text x="{x+46}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>gap or fault found in the audit</text>')


def build():
    f = Fig()
    f.text(12, 24, "Ponder site map after the navigation fixes (audited 2026-12-21, with the planned redesign)", 18, INK, bold=True, check=False)
    f.text(12, 46, "Every address survives a reload and every back link names its origin. Still open: two headers, "
                   "section tabs not in the address, the planned KE and Methods stage.", 13, SEC, check=False)
    f.lane(8, 146, "PUBLIC")
    f.lane(160, 358, "CONSOLE: left panel, one click to any tab")
    f.lane(524, 628, "WORKSPACES: Back, Project, Account, Menu (opens the tabs)")
    f.node("land", "F", 14, 110, 134, "Landing", "#/landing")
    f.node("expl", "F", 14, 200, 134, "Explorer", "visitors only")
    tabs = [("t_proj", "Projects", 110, "#/console/projects"), ("t_ke", "KEs", 190, None), ("t_ker", "KERs", 270, None),
            ("t_aop", "AOPs", 350, None), ("t_ev", "Evidence, Methods", 410, None),
            ("t_acc", "Account tabs", 460, "Account, Settings, Prompts"), ("t_adm", "Admin tabs", 510, "Users, Rights, Perf.")]
    for i, t, y, sub in tabs:
        f.node(i, "C", 190, y, 150, t, sub)
    f.hub([y for _, _, y, _ in tabs])
    f.node("pp", "C", 365, 110, 145, "Project page", "#/project/id")
    f.node("kent", "F", 548, 110, 160, "KER entry", "#/ker")
    f.node("kep", "F", 548, 190, 160, "KE workspace", "#/ke/id")
    f.node("aopw", "F", 548, 350, 160, "AOP workspace", "#/aop/id[/screen]")
    f.node("run", "F", 810, 110, 160, "Run page", "#/run/id, reload ok")
    f.node("ev", "F", 810, 270, 160, "KER workspace", "#/ker/id")
    # entry
    f.edge("land-hub", [(148, 110), (168, 110)])
    f.edge("land-expl", [(110, 129), (110, 181)], start=True)
    # open an item (both ways: the back link names the origin)
    f.edge("proj-pp", [(340, 110), (365, 110)], start=True)
    f.edge("ke-kep", [(340, 190), (548, 190)], start=True)
    f.edge("ker-ev", [(340, 270), (810, 270)], start=True)
    f.edge("aop-aopw", [(340, 350), (548, 350)], start=True)
    # run flow
    f.edge("pp-kent", [(510, 110), (548, 110)], start=True)
    f.edge("kent-run", [(708, 110), (810, 110)])
    f.text(759, 102, "start run", 12.5, SEC, anchor="middle")
    f.edge("run-ev", [(890, 129), (890, 251)])
    f.text(900, 195, "done", 12.5, SEC)
    # item links built since 2026-12-18
    f.edge("aop-ev", [(708, 350), (850, 350), (850, 289)], start=True)
    f.text(716, 342, "KER", 12.5, SEC)
    f.edge("aop-ke", [(628, 331), (628, 209)], start=True)
    f.text(637, 300, "KE", 12.5, SEC)
    f.edge("pp-kep", [(437, 129), (437, 204), (548, 204)])
    # planned
    planned(f, "ev-kep", [(830, 251), (830, 230), (668, 230), (668, 209)])
    f.text(822, 246, "planned: KE block", 12.5, INK, anchor="end")
    # gaps
    f.dead("d_section", 970, 270, 16, 0, ["Section tabs not", "in the address"])
    f.text(548, 440, "Back names its origin; a pasted link falls back to", 12.5, SEC)
    f.text(548, 454, "the item's kind. Section tabs are not in the address.", 12.5, SEC)
    f.text(548, 476, "Console and workspace headers both have the account", 12.5, SEC)
    f.text(548, 490, "menu; they are still two components. Key gate has no address.", 12.5, SEC)
    f.text(548, 512, "Planned: KE and Methods stage inside the run (WP 7a).", 12.5, INK)
    f.text(548, 526, "Run page leaves when the verdict is done.", 12.5, INK)
    legend(f, 596)
    f.text(12, 626, "Not drawn: tab-to-tab links (one click from the panel), Platform, Account and Menu dropdowns, AOP switch dialog "
                    "(other project), user drawer, About, API docs.", 12.5, SEC, check=False)
    f.text(12, 644, "Old addresses #/database, #/statements, #/prompts, #/settings redirect to console tabs. "
                    "Facts: read from source, 2026-12-21.", 12.5, SEC, check=False)
    return f


f = build()
errs, cross = f.check()
print(f"{len(f.edges)} edges drawn, {cross} right-angle crossings, {len(errs)} problems")
for e in errs:
    print("  FAIL", e)
if errs:
    sys.exit(1)
Path(OUT, "site_map_current_2026-12-21.svg").write_text(f.svg(), encoding="utf-8")
