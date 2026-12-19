"""Builds site_map_current.svg and site_map_proposed.svg (static node-link diagrams).

Same node positions in both figures. Fails the build when two edges share a line segment,
or when an edge runs through a node or a text label.
"""
import sys
from xml.sax.saxutils import escape

OUT = sys.argv[1]
W, H = 1160, 665
INK, SEC, EDGE, RED, HUB = "#191919", "#666666", "#8c8c8c", "#dc3c3d", "#c2c2c2"
KIND = {  # palette slots 1 and 2: blue, orange
    "C": dict(col="#257de0", tint="#eaf3fd", txt="#ffffff"),
    "F": dict(col="#f47230", tint="#fef0e8", txt="#ffffff"),
}
FONT = 'font-family="Segoe UI, system-ui, -apple-system, Arial, sans-serif"'
CW = 6.7  # estimated glyph width at 12.5 px, for the collision check


class Fig:
    def __init__(self):
        self.parts, self.nodes, self.edges, self.texts = [], {}, [], []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=12.5, fill=INK, weight="normal", anchor="start", check=True, bold=False):
        w = len(s) * CW * (size / 12.5)
        x0 = x if anchor == "start" else (x - w if anchor == "end" else x - w / 2)
        if check:
            self.texts.append((s, x0, y - 11, x0 + w, y + 2))
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{"bold" if bold else weight}" '
                 f'text-anchor="{anchor}" {FONT}>{escape(s)}</text>')

    def node(self, nid, kind, x, yc, w, label, sub=None, h=None):
        h = h or (38 if sub else 30)
        k = KIND[kind]
        y = yc - h / 2
        self.nodes[nid] = (x, y, x + w, y + h)
        rx = 8 if kind == "C" else 0
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{k["tint"]}" '
                 f'stroke="{k["col"]}" stroke-width="2"/>')
        bx = x + 17
        self.add(f'<circle cx="{bx}" cy="{yc}" r="8.5" fill="{k["col"]}"/>')
        self.add(f'<text x="{bx}" y="{yc + 4.2}" font-size="11.5" fill="{k["txt"]}" font-weight="bold" '
                 f'text-anchor="middle" {FONT}>{kind}</text>')
        tx = bx + 14
        if sub:
            self.add(f'<text x="{tx}" y="{yc - 1}" font-size="13" fill="{INK}" font-weight="600" {FONT}>{escape(label)}</text>')
            self.add(f'<text x="{tx}" y="{yc + 13}" font-size="12.5" fill="{SEC}" {FONT}>{escape(sub)}</text>')
        else:
            self.add(f'<text x="{tx}" y="{yc + 4.3}" font-size="13" fill="{INK}" font-weight="600" {FONT}>{escape(label)}</text>')

    def edge(self, name, pts, start=False, end=True, new=False, dead=False):
        self.edges.append((name, pts, dead))
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        col = RED if dead else (INK if new else EDGE)
        sw = 1.3 if not new else 2.4
        dsh = ' stroke-dasharray="5 4"' if dead else ""
        suf = "n" if new else "g"
        ms = f' marker-start="url(#as{suf})"' if start and not dead else ""
        me = f' marker-end="url(#ae{suf})"' if end and not dead else ""
        self.add(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}"{dsh}{ms}{me} stroke-linejoin="round"/>')

    def dead(self, name, x, y, dx, dy, lines):
        ex, ey = x + dx, y + dy
        self.edge(name, [(x, y), (ex, ey)], end=False, dead=True)
        self.add(f'<path d="M{ex-4},{ey-4} L{ex+4},{ey+4} M{ex+4},{ey-4} L{ex-4},{ey+4}" stroke="{RED}" stroke-width="2" fill="none"/>')
        for i, ln in enumerate(lines):
            self.text(ex + 10, ey + 4 + i * 14 - (len(lines) - 1) * 7, ln)

    def lane(self, x, w, title, y0=62, y1=560):
        self.add(f'<rect x="{x}" y="{y0}" width="{w}" height="{y1-y0}" rx="6" fill="#f9f9f9" stroke="#e7e7e7"/>')
        self.text(x + 8, y0 + 17, title, 12, SEC, bold=True, check=False)

    def hub(self, ys):
        self.add(f'<rect x="168" y="{min(ys)-14}" width="6" height="{max(ys)-min(ys)+28}" rx="3" fill="{HUB}"/>')
        for y in ys:
            self.add(f'<path d="M174,{y} L190,{y}" stroke="{HUB}" stroke-width="2"/>')

    def check(self):
        errs = []
        segs = []
        for name, pts, _ in self.edges:
            for a, b in zip(pts, pts[1:]):
                segs.append((name, a, b))
        # 1. collinear overlap
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                n1, a1, b1 = segs[i]
                n2, a2, b2 = segs[j]
                if a1[1] == b1[1] and a2[1] == b2[1] and abs(a1[1] - a2[1]) < 0.5:
                    lo, hi = max(min(a1[0], b1[0]), min(a2[0], b2[0])), min(max(a1[0], b1[0]), max(a2[0], b2[0]))
                    if hi - lo > 0.5:
                        errs.append(f"overlap (h) {n1} / {n2}")
                if a1[0] == b1[0] and a2[0] == b2[0] and abs(a1[0] - a2[0]) < 0.5:
                    lo, hi = max(min(a1[1], b1[1]), min(a2[1], b2[1])), min(max(a1[1], b1[1]), max(a2[1], b2[1]))
                    if hi - lo > 0.5:
                        errs.append(f"overlap (v) {n1} / {n2}")

        def hits(a, b, box, pad=0.5):
            x0, y0, x1, y1 = box
            x0, y0, x1, y1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
            sx0, sx1 = sorted((a[0], b[0]))
            sy0, sy1 = sorted((a[1], b[1]))
            return sx1 > x0 and sx0 < x1 and sy1 > y0 and sy0 < y1
        # 2. segment through node
        for n, a, b in segs:
            for nid, box in self.nodes.items():
                if hits(a, b, box):
                    errs.append(f"edge {n} runs through node {nid}")
        # 3. segment through text, text over node, text over text
            for s, x0, y0, x1, y1 in self.texts:
                if hits(a, b, (x0, y0, x1, y1), pad=0):
                    errs.append(f"edge {n} runs through text '{s}'")
        for s, x0, y0, x1, y1 in self.texts:
            for nid, box in self.nodes.items():
                if x1 > box[0] and x0 < box[2] and y1 > box[1] and y0 < box[3]:
                    errs.append(f"text '{s}' on node {nid}")
        for i in range(len(self.texts)):
            for j in range(i + 1, len(self.texts)):
                a, b = self.texts[i], self.texts[j]
                if a[3] > b[1] and a[1] < b[3] and a[4] > b[2] and a[2] < b[4]:
                    errs.append(f"text '{a[0]}' overlaps '{b[0]}'")
        # crossings (all must be right-angle by construction: no collinear overlap)
        cross = 0
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                _, a1, b1 = segs[i]
                _, a2, b2 = segs[j]
                if a1[1] == b1[1] and a2[0] == b2[0]:
                    h, v = (a1, b1), (a2, b2)
                elif a1[0] == b1[0] and a2[1] == b2[1]:
                    h, v = (a2, b2), (a1, b1)
                else:
                    continue
                if min(h[0][0], h[1][0]) < v[0][0] < max(h[0][0], h[1][0]) and min(v[0][1], v[1][1]) < h[0][1] < max(v[0][1], v[1][1]):
                    cross += 1
        return errs, cross

    def svg(self):
        defs = '<defs>'
        for suf, col in (("g", EDGE), ("n", INK)):
            mw = 7 if suf == "g" else 4.2
            defs += (f'<marker id="ae{suf}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{mw}" markerHeight="{mw}" orient="auto">'
                     f'<path d="M0,1 L9,5 L0,9 z" fill="{col}"/></marker>'
                     f'<marker id="as{suf}" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="{mw}" markerHeight="{mw}" orient="auto-start-reverse">'
                     f'<path d="M0,1 L9,5 L0,9 z" fill="{col}"/></marker>')
        defs += '</defs>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                f'{defs}<rect width="{W}" height="{H}" fill="#ffffff"/>' + "".join(self.parts) + "</svg>")


def legend(f, y, new):
    x = 12
    for k, t in (("C", "Inside the console (left panel stays)"), ("F", "Full page")):
        kk = KIND[k]
        f.add(f'<circle cx="{x+9}" cy="{y}" r="8.5" fill="{kk["col"]}"/>')
        f.add(f'<text x="{x+9}" y="{y+4.2}" font-size="11.5" fill="#fff" font-weight="bold" text-anchor="middle" {FONT}>{k}</text>')
        f.add(f'<text x="{x+24}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>{escape(t)}</text>')
        x += 24 + len(t) * 6.6 + 26
    f.add(f'<path d="M{x},{y} L{x+36},{y}" stroke="{EDGE}" stroke-width="1.3" marker-end="url(#aeg)"/>')
    f.add(f'<text x="{x+44}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>link</text>')
    x += 100
    if new:
        f.add(f'<path d="M{x},{y} L{x+36},{y}" stroke="{INK}" stroke-width="2.4" marker-end="url(#aen)"/>')
        f.add(f'<text x="{x+44}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>new link</text>')
    else:
        f.add(f'<path d="M{x},{y} L{x+30},{y}" stroke="{RED}" stroke-width="1.3" stroke-dasharray="5 4"/>')
        f.add(f'<path d="M{x+34},{y-4} l8,8 m0,-8 l-8,8" stroke="{RED}" stroke-width="2" fill="none"/>')
        f.add(f'<text x="{x+50}" y="{y+4.3}" font-size="12.5" fill="{INK}" {FONT}>dead end or broken link</text>')


def build(proposed):
    f = Fig()
    f.text(12, 24, "Ponder site map, proposed" if proposed else "Ponder site map today", 18, INK, bold=True, check=False)
    f.text(12, 46, ("Same pages, same places: every page has a way back to where you came from, and nothing leads nowhere."
                    if proposed else
                    "You can open every page, but the way back lands on Projects, and six links lead nowhere or are missing."),
           13, SEC, check=False)
    f.lane(8, 146, "PUBLIC")
    f.lane(160, 358, "CONSOLE: left panel, one click to any tab")
    f.lane(524, 628, "FULL PAGES: panel hidden, button expands it" if proposed else "FULL PAGES: replace the console")
    # nodes (same in both figures)
    f.node("land", "F", 14, 110, 134, "Landing", "sign in")
    f.node("expl", "F", 14, 200, 134, "Explorer", "logged out only")
    tabs = [("t_proj", "Projects", 110, None), ("t_ke", "KEs", 190, None), ("t_ker", "KERs", 270, None),
            ("t_aop", "AOPs", 350, None), ("t_oth", "Other tabs", 430, "Evidence, more"),
            ("t_adm", "Admin tabs", 500, "Users, Performance")]
    for i, t, y, sub in tabs:
        f.node(i, "C", 190, y, 150, t, sub)
    f.hub([y for _, _, y, _ in tabs])
    f.node("pp", "C", 365, 110, 145, "Project page", "settings, new")
    back = lambda cur, new: new if proposed else cur
    f.node("kent", "F", 548, 110, 160, "KER entry", back("back: Projects tab", "back: origin tab"))
    f.node("kep", "F", 548, 190, 160, "KE workspace", "back: KEs tab")
    f.node("aopw", "F", 548, 350, 160, "AOP workspace", back("back: KER entry", "back: origin tab"))
    f.node("run", "F", 810, 110, 160, "Run progress", "reopen via Platform" if proposed else "live log, cancel")
    f.node("ev", "F", 810, 270, 160, "KER workspace", back("back: Projects tab", "back: origin tab"))
    # entry
    f.edge("land-hub", [(148, 110), (168, 110)])
    f.edge("land-expl", [(110, 129), (110, 181)], start=True)
    # open an item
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
    if proposed:
        f.edge("aop-ev", [(708, 350), (850, 350), (850, 289)], start=True, new=True)
        f.text(716, 342, "open KER", 12.5, INK)
        f.edge("aop-ke", [(628, 331), (628, 209)], start=True, new=True)
        f.text(637, 300, "open KE", 12.5, INK)
        f.edge("pp-kep", [(437, 129), (437, 204), (548, 204)], new=True)
        f.text(429, 148, "new: KE row opens", 12.5, INK, anchor="end")
        f.text(429, 162, "its KE workspace", 12.5, INK, anchor="end")
        f.text(985, 104, "New: the failure-notice link", 12.5, INK)
        f.text(985, 118, "returns to the console.", 12.5, INK)
        f.text(985, 140, "New: the Platform menu", 12.5, INK)
        f.text(985, 154, "reopens a running job.", 12.5, INK)
        f.text(548, 440, "Back goes to the page you opened from, with its", 12.5, SEC)
        f.text(548, 454, "AOP, KER, screen and tab kept in the address.", 12.5, SEC)
        f.text(548, 476, "The panel button is on every full page and", 12.5, SEC)
        f.text(548, 490, "opens the same tab list as the console.", 12.5, SEC)
    else:
        f.dead("d_ke", 420, 129, 0, 24, ["KE rows have", "no KE link"])
        f.dead("d_run1", 970, 110, 16, 0, ["Link to Console", "does nothing"])
        f.dead("d_aop", 628, 369, 0, 24, ["AOP workspace: no link to the", "KE or KER workspace (a KER", "only opens inside the AOP)"])
        f.dead("d_kepage", 708, 190, 16, 0, ["AOP names are", "plain text"])
        f.dead("d_evaop", 890, 289, 0, 24, ["No link to its AOPs"])
        f.dead("d_run2", 940, 129, 0, 24, ["Running job: no", "link from Platform"])
        f.text(548, 440, "Back from every full page goes to the Projects", 12.5, SEC)
        f.text(548, 454, "tab (AOP workspace: to KER entry). Tab and", 12.5, SEC)
        f.text(548, 468, "filters are lost.", 12.5, SEC)
    legend(f, 596, proposed)
    f.text(12, 626, "Every tab is one click from every other tab inside the console, so tab-to-tab links are not drawn. "
                    "Menus (header Menu, Platform, Account) are not drawn.", 12.5, SEC, check=False)
    f.text(12, 644, "Not drawn (see the tables): Evidence, Methods, Library views, user drawer, About, API docs, key and setup gates.",
           12.5, SEC, check=False)
    return f


for name, prop in (("current", False), ("proposed", True)):
    f = build(prop)
    errs, cross = f.check()
    n = len(f.edges)
    print(f"{name}: {n} edges drawn, {cross} right-angle crossings, {len(errs)} problems")
    for e in errs:
        print("  FAIL", e)
    if errs:
        sys.exit(1)
    open(f"{OUT}/site_map_{name}.svg", "w", encoding="utf-8").write(f.svg())
