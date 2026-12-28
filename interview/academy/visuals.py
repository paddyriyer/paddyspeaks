"""One drawing per module, defined once and rendered twice: inline SVG for the page, native shapes for the deck.

Colours carry meaning everywhere: blue = normal flow, green = validated/optimised, orange = redistribution or
intermediate, red = bottleneck/wrong/failure, dashed = boundary or optional.
"""
from __future__ import annotations

import html

HUE = {"blue": ("#2563a8", "#e6effa"), "green": ("#23744a", "#e3f3ea"), "orange": ("#a85a08", "#fdf0df"),
       "red": ("#b3261e", "#fde9e7"), "grey": ("#5c574f", "#f1eee8")}


class Pic:
    def __init__(self, w: int, h: int, claim: str):
        self.w, self.h, self.claim, self.items = w, h, claim, []

    def box(self, x, y, w, h, text, hue="blue", dashed=False, size=13):
        self.items.append(("box", x, y, w, h, text, hue, dashed, size)); return self

    def text(self, x, y, text, hue="grey", size=13, anchor="start", bold=False):
        self.items.append(("text", x, y, text, hue, size, anchor, bold)); return self

    def arrow(self, x1, y1, x2, y2, hue="blue", label="", dashed=False, width=2):
        self.items.append(("arrow", x1, y1, x2, y2, hue, label, dashed, width)); return self

    def line(self, x1, y1, x2, y2, hue="grey", dashed=True):
        self.items.append(("line", x1, y1, x2, y2, hue, dashed)); return self

    def svg(self, uid: str) -> str:
        e = html.escape
        out = [f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{e(self.claim, True)}" xmlns="http://www.w3.org/2000/svg" '
               'font-family="Inter,system-ui,sans-serif"><defs>']
        out += [f'<marker id="{uid}-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
                f'<path d="M0 0L10 5L0 10z" fill="{c[0]}"/></marker>' for k, c in HUE.items()]
        out.append(f'</defs><rect width="{self.w}" height="{self.h}" rx="10" fill="#fffdf9"/>')
        for it in self.items:
            if it[0] == "box":
                _, x, y, w, h, t, hue, dash, size = it
                ink, bg = HUE[hue]
                out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{bg}" stroke="{ink}" stroke-width="1.6"{" stroke-dasharray=\"5 4\"" if dash else ""}/>')
                ls = t.split("\n") if t else []
                y0 = y + h / 2 - (len(ls) - 1) * size * .62 + size * .35
                out += [f'<text x="{x + w / 2}" y="{y0 + i * size * 1.24:.1f}" text-anchor="middle" font-size="{size}" fill="#26221c"'
                        f'{" font-weight=\"600\"" if i == 0 else ""}>{e(l)}</text>' for i, l in enumerate(ls)]
            elif it[0] == "text":
                _, x, y, t, hue, size, anchor, bold = it
                out.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{HUE[hue][0]}"{" font-weight=\"600\"" if bold else ""}>{e(t)}</text>')
            elif it[0] == "arrow":
                _, x1, y1, x2, y2, hue, label, dash, width = it
                out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{HUE[hue][0]}" stroke-width="{width}" marker-end="url(#{uid}-{hue})"{" stroke-dasharray=\"5 4\"" if dash else ""}/>')
                if label:
                    out.append(f'<text x="{(x1 + x2) / 2}" y="{(y1 + y2) / 2 - 7}" font-size="12" text-anchor="middle" fill="{HUE[hue][0]}">{e(label)}</text>')
            else:
                _, x1, y1, x2, y2, hue, dash = it
                out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{HUE[hue][0]}" stroke-width="1.4"{" stroke-dasharray=\"6 5\"" if dash else ""}/>')
        return "".join(out) + "</svg>"

    def pptx(self, slide, left, top, width):
        """Draw as native, editable PowerPoint shapes. All lengths in EMU."""
        from pptx.dml.color import RGBColor
        from pptx.enum.dml import MSO_LINE
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
        from pptx.oxml.ns import qn
        from pptx.util import Emu, Pt
        k = width / self.w
        rgb = lambda s: RGBColor.from_string(s.lstrip("#"))
        pt = lambda size: Pt(max(9, round(size * k / 12700)))
        X, Y = (lambda v: Emu(int(left + v * k))), (lambda v: Emu(int(top + v * k)))

        def label(x, y, w, h, t, size, color, align, bold=False):
            b = slide.shapes.add_textbox(X(x), Y(y), Emu(int(w * k)), Emu(int(h * k))); f = b.text_frame
            f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0; f.word_wrap = True
            f.text = t; f.paragraphs[0].alignment = align; r = f.paragraphs[0].runs[0]
            r.font.size, r.font.color.rgb, r.font.bold = pt(size), rgb(color), bold
        al = {"start": PP_ALIGN.LEFT, "middle": PP_ALIGN.CENTER, "end": PP_ALIGN.RIGHT}
        for it in self.items:
            if it[0] == "box":
                _, x, y, w, h, t, hue, dash, size = it
                s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, X(x), Y(y), Emu(int(w * k)), Emu(int(h * k)))
                s.adjustments[0] = .06; s.fill.solid(); s.fill.fore_color.rgb = rgb(HUE[hue][1]); s.line.color.rgb = rgb(HUE[hue][0]); s.line.width = Pt(1.25); s.shadow.inherit = False
                if dash: s.line.dash_style = MSO_LINE.DASH
                f = s.text_frame; f.margin_left = f.margin_right = Emu(20000); f.margin_top = f.margin_bottom = 0; f.vertical_anchor = MSO_ANCHOR.MIDDLE; f.word_wrap = False
                for i, l in enumerate(t.split("\n") if t else []):
                    p = f.paragraphs[0] if i == 0 else f.add_paragraph(); p.alignment = PP_ALIGN.CENTER; r = p.add_run(); r.text = l
                    r.font.size, r.font.bold, r.font.color.rgb = pt(size), i == 0, rgb("#26221c")
            elif it[0] == "text":
                _, x, y, t, hue, size, anchor, bold = it
                w = len(t) * size * .62 + 24; x0 = x - {"start": 0, "middle": w / 2, "end": w}[anchor]
                label(x0, y - size, w, size * 1.3, t, size, HUE[hue][0], al[anchor], bold)
            else:
                x1, y1, x2, y2, hue = it[1:6]
                c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, X(x1), Y(y1), X(x2), Y(y2))
                c.line.color.rgb = rgb(HUE[hue][0]); c.line.width = Pt(it[8] if it[0] == "arrow" else 1.2)
                if (it[7] if it[0] == "arrow" else it[6]): c.line.dash_style = MSO_LINE.DASH
                if it[0] == "arrow":
                    ln = c.line._get_or_add_ln(); ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle"}))
                    if it[6]: label((x1 + x2) / 2 - 150, (y1 + y2) / 2 - 21, 300, 15, it[6], 12, HUE[hue][0], PP_ALIGN.CENTER)


def dm01(m):
    p = Pic(860, 400, "Three facts at three grains share conformed dimensions and meet only after aggregation")
    p.text(20, 28, "Wrong: one wide table", "red", 15, bold=True)
    p.box(20, 44, 230, 74, "line × shipment × refund\nL1 appears 4 times\n$100 is read as $400", "red")
    p.text(20, 162, "Right: one fact per process", "green", 15, bold=True)
    for i, (n, g) in enumerate((("fact_sales_line", "1 row = order line"), ("fact_shipment_line", "1 row = line in a shipment"), ("fact_refund_line", "1 row = one refund"))):
        y = 178 + i * 72
        p.box(20, y, 230, 54, f"{n}\n{g}", "blue")
        p.arrow(250, y + 27, 556, y + 27, "blue", "group by region, month")
        p.box(560, y, 120, 54, "1 row per\nregion, month", "orange")
        p.arrow(680, y + 27, 736, 277, "green")
    p.box(740, 240, 104, 74, "FULL JOIN\none to one\n$100 stays $100", "green", size=12)
    p.box(300, 44, 380, 74, "Conformed dimensions\ndate · customer (Type 2) · product · store\nsame keys and meanings for every fact", "grey", True)
    return p


def recorded_sql(key):
    import json
    from pathlib import Path
    return json.loads((Path(__file__).parent / "evidence" / "sql.json").read_text())[key]["rows"]


def dm02(m):
    p = Pic(860, 350, "A fee belongs to the order: divide it by a rule, or keep it in its own fact")
    p.text(20, 28, "Wrong: copied to each line", "red", 14, bold=True); p.text(330, 28, "Right: divided", "green", 14, bold=True)
    p.box(20, 100, 100, 60, "order O1\nfee 5.00", "grey")
    share = [r[4] for r in recorded_sql("30_dm_grain:allocated")[:3]]
    for i, d in enumerate(("pizza", "salad", "pizza")):
        y = 44 + i * 62
        p.arrow(120, 130, 166, y + 24, "red"); p.box(170, y, 120, 48, f"{d}\nfee 5.00", "red")
        p.box(330, y, 130, 48, f"{d}\nfee {share[i]:.2f}", "green")
    p.text(230, 252, "15.00", "red", 17, "middle", True); p.text(395, 252, "5.00", "green", 17, "middle", True)
    p.line(490, 40, 490, 330); p.text(515, 28, "Three processes, three grains", "grey", 14, bold=True)
    for i, (n, g) in enumerate((("fact_order_line", "1 row = 1 line"), ("fact_order", "1 row = 1 order"), ("fact_trip", "1 row = 1 trip"))):
        p.box(515, 44 + i * 100, 170, 54, f"{n}\n{g}")
        if i: p.arrow(600, 44 + i * 100, 600, 44 + i * 100 - 42, "blue"); p.text(612, 44 + i * 100 - 18, "1 to many", "grey", 12)
    p.text(700, 66, "amount, fee share", "grey", 12); p.text(700, 166, "delivery fee", "grey", 12); p.text(700, 266, "courier cost", "grey", 12)
    p.text(20, 320, "SUM(DISTINCT fee) breaks when two orders have the same fee.", "red", 13, bold=True)
    return p


def dm03(m):
    p = Pic(860, 350, "Events are the base; two snapshots answer what events can't answer quickly")
    x = lambda day: 110 + day * 7.3
    for n, d in (("January", 0), ("February", 31), ("March", 59)): p.text(x(d) + 4, 24, n, "grey", 13)
    for d in (31, 59, 90): p.line(x(d), 12, x(d), 176)
    p.text(20, 58, "Claim A", "grey", 13, bold=True); p.box(x(4), 40, x(19) - x(4), 28, "open", "blue"); p.box(x(63), 40, x(90) - x(63), 28, "open again", "orange")
    p.text(20, 100, "Claim B", "grey", 13, bold=True); p.box(x(9), 82, x(45) - x(9), 28, "open", "blue")
    p.text(20, 142, "Claim C", "grey", 13, bold=True); p.box(x(31), 124, x(90) - x(31), 28, "open, no event in March", "blue")
    a, b = ([r[1] for r in recorded_sql(f"31_dm_three_facts:{n}")] for n in ("periodic", "wrong_open_from_accumulating"))
    p.text(20, 198, "Open at month end", "grey", 13, bold=True)
    for d, g, w in zip((31, 59, 90), a, b):
        p.text(x(d), 198, str(g), "green", 17, "middle", True); g == w or p.text(x(d) + 26, 198, f"not {w}", "red", 13, "start", True)
    p.line(20, 216, 840, 216)
    p.box(20, 246, 220, 60, "fact_claim_event\n1 row = 1 event: how much paid"); p.arrow(240, 266, 316, 250, "green"); p.arrow(240, 286, 316, 312, "green")
    p.box(320, 230, 250, 46, "fact_claim_month\n1 row = claim at month end", "green"); p.text(585, 257, "how many open", "green", 13, bold=True)
    p.box(320, 290, 250, 46, "fact_claim\n1 row = 1 claim, updated", "orange"); p.text(585, 310, "how long between steps;", "orange", 13, bold=True); p.text(585, 328, "forgets its own past", "orange", 13)
    return p


def dm04(m):
    p = Pic(860, 330, "What was offered, minus what sold; then ask the stock table why")
    for x, t in ((20, "Offered"), (200, "Units sold"), (380, "Days in stock"), (580, "What it means")): p.text(x, 28, t, "grey", 14, bold=True)
    sold = recorded_sql("32_dm_factless:coverage_result"); why = recorded_sql("32_dm_factless:why_no_sale")
    for i, (s, w) in enumerate(zip(sold, why)):
        y = 42 + i * 44; zero = s[2] == 0
        p.box(20, y, 130, 34, f"{s[0]}, {s[1]}", "blue"); p.arrow(150, y + 17, 196, y + 17, "blue")
        p.box(200, y, 130, 34, str(s[2]), "red" if zero else "green")
        p.box(380, y, 130, 34, f"{w[3]} of {w[2]}", "red" if w[3] == 0 else "grey")
        p.text(580, y + 22, "sold" if not zero else "the shelf was empty" if w[3] == 0 else "on the shelf, nobody bought", "green" if not zero else "orange" if w[3] == 0 else "red", 13, bold=zero)
    p.line(20, 274, 840, 274)
    p.text(20, 302, "The sales table alone says: 3 of 3 promoted products sold. A product without a sale has no row in it.", "red", 13, bold=True)
    return p


def dm05(m):
    p = Pic(860, 340, "Bring both facts to the shared level, translate the names, then full join")
    p.box(20, 40, 170, 54, "fact_sales\n1 row = 1 receipt"); p.box(20, 230, 170, 54, "fact_budget\n1 row = region and month")
    p.arrow(190, 67, 266, 67, "blue", "group"); p.box(270, 40, 170, 54, "per region, month\nWest 300, Asia 80", "orange")
    p.arrow(190, 257, 266, 257, "blue", "map"); p.box(270, 230, 170, 54, "names translated\nAPAC is Asia", "orange")
    p.box(270, 134, 170, 54, "dim_region\none row per region, all codes", "grey", True, size=12); p.arrow(355, 188, 355, 226, "grey"); p.arrow(355, 134, 355, 98, "grey")
    p.arrow(440, 67, 546, 140, "green"); p.arrow(440, 257, 546, 182, "green"); p.box(550, 134, 90, 54, "FULL\nJOIN", "green")
    p.arrow(640, 161, 676, 161, "green")
    p.text(690, 58, "Sales / budget", "grey", 13, bold=True)
    for i, r in enumerate(recorded_sql("33_dm_conformed:correct")): p.box(680, 72 + i * 62, 160, 50, f"{r[0]}\n{r[2]} / {r[3]}", "green")
    p.text(20, 320, "Joined to receipts instead: West's budget is 960, and Asia and North are gone.", "red", 13, bold=True)
    return p


def dm06(m):
    p = Pic(860, 330, "One date table in two roles, and each role has its own name")
    p.box(300, 100, 230, 120, "fact_order\norder_date_key\nship_date_key\nflags_key\norder_number", "blue")
    p.box(20, 60, 190, 54, "dim_date as order date\nMarch: 320", "green"); p.box(20, 200, 190, 54, "dim_date as ship date\nMarch: 300", "orange")
    p.arrow(210, 87, 296, 130, "green"); p.arrow(210, 227, 296, 180, "orange"); p.text(20, 50, "1 day to many orders, twice", "grey", 12)
    p.box(620, 60, 220, 54, "dim_order_flags\none row per combination", "grey"); p.arrow(620, 87, 534, 140, "grey"); p.text(620, 50, "1 to many orders", "grey", 12)
    p.box(620, 200, 220, 54, "order number\nno table: it describes nothing", "grey", True); p.line(534, 200, 616, 227)
    p.text(415, 90, "1 row = 1 order", "grey", 12, "middle")
    p.text(20, 272, "ship date \"not yet\" is a row, not a NULL", "orange", 13)
    p.text(20, 310, "One join for both dates: 200. Only orders placed and shipped in March are left.", "red", 13, bold=True)
    return p


def dm07(m):
    p = Pic(860, 330, "The same sales, three correct reports: the question decides the type")
    p.text(20, 28, "Customer C1", "grey", 14, bold=True)
    for x, w, r, h, s in ((20, 200, "West", "grey", 100), (220, 200, "North", "orange", 40), (420, 200, "East", "green", 60)):
        p.box(x, 40, w, 40, r, h); p.arrow(x + 100, 116, x + 100, 84, "blue"); p.text(x + 100, 132, f"sale {s}", "blue", 13, "middle")
    p.text(640, 66, "C2: always West, sale 70", "grey", 13)
    p.line(20, 150, 840, 150)
    for x, t in ((330, "West"), (430, "North"), (530, "East")): p.text(x + 40, 178, t, "grey", 13, "middle", True)
    t = {r[0]: r[1:] for r in recorded_sql("35_dm_scd_types:three_answers")}
    for i, (q, k, h) in enumerate((("Region at the sale", "Type 2", "blue"), ("Region today", "Type 1", "green"), ("First region", "Type 0", "orange"))):
        y = 190 + i * 40; p.text(20, y + 21, q, h, 14, bold=True); p.text(220, y + 21, k, "grey", 13)
        for x, r in ((330, "West"), (430, "North"), (530, "East")): p.box(x, y, 80, 32, str(t[r][i]), h)
        p.text(640, y + 21, "= 270", "grey", 14, bold=True)
    p.text(720, 232, "Type 6 keeps", "grey", 13); p.text(720, 250, "all three", "grey", 13)
    return p


def dm08(m):
    p = Pic(860, 330, "Facts keep their first key; a separate table says who is the same person")
    for x, t in ((20, "Source"), (240, "customer_key"), (480, "same_person"), (690, "Report")): p.text(x, 28, t, "grey", 14, bold=True)
    for i, (s, k) in enumerate((("shop 17", 1), ("shop 42", 2), ("crm 17", 3), ("crm 88", 4))):
        y = 44 + i * 52; p.box(20, y, 130, 38, s, "blue"); p.arrow(150, y + 19, 236, y + 19, "blue"); p.box(240, y, 90, 38, str(k), "blue")
    p.arrow(330, 63, 476, 63, "grey"); p.arrow(330, 115, 476, 78, "orange", "2 is 1"); p.box(480, 44, 130, 54, "person 1\n20 March, e-mail", "orange", True, size=12)
    p.arrow(610, 70, 686, 70, "green"); p.box(690, 44, 150, 54, "person 1\nsales 150", "green")
    p.arrow(330, 167, 686, 167, "green"); p.box(690, 148, 150, 38, "person 3", "green"); p.arrow(330, 219, 686, 219, "green"); p.box(690, 200, 150, 38, "person 4", "green")
    p.line(20, 262, 840, 262)
    p.text(20, 288, "Wrong merge? Delete one row in same_person. The facts were never touched.", "green", 13, bold=True)
    p.text(20, 312, "With the source number as key, shop 17 and crm 17 are one customer: two strangers, 130.", "red", 13, bold=True)
    return p


def dm09(m):
    p = Pic(860, 330, "Three kinds of late, three repairs; only the last one changes loaded facts")
    for i, (h, t, a, b, note) in enumerate((("orange", "Customer unknown", "placeholder C9\nregion Unknown", "same row filled in\nregion South", "facts untouched"),
                                            ("blue", "Sale arrives late", "sale of 5 March\narrives 20 March", "version valid on 5 March\nWest, not East", "facts untouched"),
                                            ("red", "Move was earlier", "C1 moved 4 March\nnot 10 March", "facts of 4 to 9 March\nget the East key", "facts corrected"))):
        y = 30 + i * 92; p.text(20, y + 34, t, h, 14, bold=True)
        p.box(190, y, 180, 56, a, h); p.arrow(370, y + 28, 446, y + 28, h); p.box(450, y, 210, 56, b, "green")
        p.text(680, y + 34, note, "red" if i == 2 else "green", 13, bold=True)
    p.text(20, 314, "Always 180 in total. An inner join would have shown 140.", "grey", 13, bold=True)
    return p


def dm10(m):
    p = Pic(860, 330, "Share adds up to the bank's total; access doesn't, and shouldn't")
    p.text(20, 28, "Balance, 28 February", "grey", 14, bold=True); p.text(300, 28, "Bridge: weight and dates", "grey", 14, bold=True)
    p.text(560, 28, "Customer", "grey", 14, bold=True); p.text(690, 28, "Share", "green", 14, bold=True); p.text(780, 28, "Access", "orange", 14, bold=True)
    p.box(20, 72, 130, 50, "A1\n1,200"); p.box(20, 186, 130, 50, "A2\n500")
    for y, t, h, d in ((44, "Ada 0.5", "blue", False), (94, "Bo 0.5, until 10 Feb", "grey", True), (144, "Cy 0.5", "blue", False), (194, "Ada 1", "blue", False)): p.box(300, y, 190, 36, t, h, d)
    p.arrow(150, 90, 296, 62, "blue"); p.arrow(150, 98, 296, 112, "grey", dashed=True); p.arrow(150, 108, 296, 160, "blue"); p.arrow(150, 211, 296, 211, "blue")
    p.box(560, 66, 90, 40, "Ada", "grey"); p.box(560, 156, 90, 40, "Cy", "grey")
    p.arrow(490, 62, 556, 80, "blue"); p.arrow(490, 206, 556, 98, "blue"); p.arrow(490, 162, 556, 174, "blue")
    v = {r[0]: r[2:] for r in recorded_sql("38_dm_bridge:allocated")}
    for y, n in ((92, "Ada"), (182, "Cy")): p.text(690, y, f"{v[n][0]:,}", "green", 17, bold=True); p.text(780, y, f"{v[n][1]:,}", "orange", 17, bold=True)
    p.line(680, 212, 840, 212); p.text(690, 240, "1,700", "green", 17, bold=True); p.text(780, 240, "2,900", "orange", 17, bold=True)
    p.line(20, 262, 840, 262)
    p.text(20, 288, "Plain join in January: 3,500 for a bank that holds 1,500.", "red", 13, bold=True)
    p.text(20, 312, "Weights without dates: 2,500, because old and new holders both count.", "red", 13, bold=True)
    return p


def dm11(m):
    p = Pic(860, 350, "Uneven branches, and a team that moves on 1 March")
    p.box(250, 20, 130, 42, "Company", "grey")
    p.box(110, 106, 120, 42, "Sales"); p.box(400, 106, 120, 42, "Legal\n30", "orange")
    p.box(30, 192, 120, 42, "West\n10"); p.box(200, 192, 120, 42, "East")
    p.box(30, 278, 120, 42, "Team 1\n100", "red"); p.box(200, 278, 120, 42, "Team 2\n50")
    for a in ((290, 62, 190, 102), (340, 62, 440, 102), (150, 148, 100, 188), (190, 148, 250, 188), (260, 234, 260, 274)): p.arrow(*a, "blue")
    p.arrow(80, 234, 80, 274, "grey", dashed=True); p.arrow(222, 236, 140, 274, "red"); p.text(340, 262, "from 1 March", "red", 12, "start", True)
    p.line(550, 20, 550, 330)
    r = {x[0]: x[1:] for x in recorded_sql("39_dm_hierarchy:rollup")}; new = dict(recorded_sql("39_dm_hierarchy:restated"))
    for x, t in ((655, "Feb"), (725, "March"), (800, "Feb, new tree")): p.text(x, 36, t, "grey", 12, "middle", True)
    for i, n in enumerate(("Company", "West", "East")):
        y = 50 + i * 46; p.text(562, y + 23, n, "grey", 12, bold=True)
        for x, val, h in ((625, r[n][0], "blue"), (695, r[n][1], "red" if n == "East" else "blue"), (770, new.get(n, r[n][0]), "green")): p.box(x, y, 60, 36, str(val), h)
    p.text(570, 220, "East didn't spend more.", "green", 13, bold=True); p.text(570, 240, "It got a team.", "green", 13, bold=True)
    p.text(570, 284, "Fixed levels show 150: Legal has", "red", 13, bold=True); p.text(570, 304, "no team, and West's own 10 is lost.", "red", 13, bold=True)
    return p


def dm12(m):
    p = Pic(860, 330, "Both rates rose, and the total halved: the visitors moved to the weaker device")
    c = {r[0]: r[1:] for r in recorded_sql("40_dm_measures:conversion")}
    for i, (wk, mob) in enumerate((("Week 1", .1), ("Week 2", .9))):
        y = 44 + i * 84; p.text(20, y + 30, wk, "grey", 14, bold=True)
        w = 480 * mob
        p.box(100, y, w, 48, f"{c['mobile'][i]:g}%" if mob < .5 else f"mobile: 900 visits, {c['mobile'][i]:g}%", "orange"); p.box(100 + w, y, 480 - w, 48, f"{c['desktop'][i]:g}%" if mob > .5 else f"desktop: 900 visits, {c['desktop'][i]:g}%", "blue")
        p.text(610, y + 32, f"total {c['all'][i]:g}%", "green" if i == 0 else "red", 19, bold=True)
    p.text(100, 30, "mobile", "orange", 12); p.text(580, 208, "desktop", "blue", 12, "end")
    r = recorded_sql("40_dm_measures:mix")[0]
    p.line(20, 222, 840, 222)
    p.box(20, 240, 190, 44, f"better rates\n+{r[0]:g} points", "green"); p.box(230, 240, 190, 44, f"other mix\n{r[1]:g} points", "red"); p.box(460, 240, 190, 44, f"change\n{r[2]:g} points", "grey"); p.text(440, 267, "=", "grey", 16, "middle")
    p.text(20, 314, "Store orders and visits. Never the rate: an average of the two rates says that conversion rose.", "grey", 13, bold=True)
    return p


def dm13(m):
    p = Pic(860, 340, "Insert-only loading, and a star for the readers")
    p.box(20, 40, 110, 44, "CRM", "grey"); p.box(20, 150, 110, 44, "Billing", "grey"); p.box(20, 226, 110, 34, "next source", "grey", True, size=12)
    p.box(210, 90, 150, 54, "hub_customer\nC1, C2, C3", "blue")
    p.arrow(130, 72, 206, 106, "blue"); p.arrow(130, 162, 206, 130, "blue")
    p.box(410, 32, 180, 64, "satellite CRM\nC1: West, East, West", "orange"); p.box(410, 142, 180, 54, "satellite billing\nC1: 500, 900", "orange"); p.box(410, 226, 180, 34, "one more satellite", "grey", True, size=12)
    p.arrow(360, 106, 406, 70, "blue"); p.arrow(360, 128, 406, 162, "blue"); p.line(130, 243, 406, 243)
    p.arrow(590, 70, 636, 104, "green"); p.arrow(590, 164, 636, 130, "green"); p.box(640, 90, 80, 54, "PIT\nper load", "green"); p.arrow(720, 117, 746, 117, "green"); p.box(750, 90, 94, 54, "star\nfor reports", "green", size=12)
    p.line(20, 276, 840, 276)
    p.text(20, 300, "\"Insert if not there yet\" skips the return to West. Compare with the latest row only.", "red", 13, bold=True)
    p.text(20, 324, "Join both satellites without the PIT table: 3 × 2 = 6 rows for C1.", "red", 13, bold=True)
    return p


def dm14(m):
    p = Pic(860, 360, "Each past belief can still be read, because corrections only end a row")
    X = {"January": 190, "February": 340, "March": 490}
    for n, x in X.items(): p.text(x + 70, 40, n, "grey", 13, "middle", True)
    p.text(20, 40, "Known on", "grey", 13, bold=True); p.text(400, 18, "Valid for", "grey", 13, "middle")
    for i, (k, vals) in enumerate((("until 19 March", (5000, 5000, 5000)), ("20 March to 9 April", (5000, 5500, 5500)), ("from 10 April", (5000, 5400, 5400)))):
        y = 54 + i * 56; p.text(20, y + 28, k, "grey", 13)
        for (n, x), v in zip(X.items(), vals): p.box(x, y, 140, 44, f"{v:,}", {5000: "blue", 5500: "orange", 5400: "green"}[v])
    p.text(650, 82, "January and February", "blue", 12); p.text(650, 98, "payroll read this line", "blue", 12); p.text(650, 138, "March payroll and the", "orange", 12); p.text(650, 154, "auditor read this line", "orange", 12); p.text(650, 202, "true as far as we know", "green", 12)
    p.line(20, 232, 840, 232)
    b = recorded_sql("42_dm_bitemporal:both_clocks")
    for y, t, k, h in ((260, "paid", 1, "blue"), (288, "still owed", 4, "red")):
        p.text(20, y, t, h, 14, bold=True)
        for (n, x), r in zip(X.items(), b): p.text(x + 70, y, f"{r[k]:,}", h, 15, "middle", True)
    p.text(650, 288, f"= {sum(r[4] for r in b)}", "red", 17, bold=True)
    p.text(20, 336, "Type 2 keeps only the last line. It claims that we paid 5,400 in February.", "red", 13, bold=True)
    return p


def dm15(m):
    p = Pic(860, 340, "A total is computed again from the detail; it isn't the sum of the rows above")
    for x, t in ((20, "Total row"), (200, "On the dashboard"), (380, "Defined once"), (560, "Why")): p.text(x, 28, t, "grey", 14, bold=True)
    w, g = recorded_sql("43_dm_semantic:wrong_dashboard")[-1], recorded_sql("43_dm_semantic:semantic")[-1]
    for i, (n, k, why) in enumerate((("Revenue", 1, "additive: safe either way"), ("Customers", 2, "C1 is in two regions"), ("Orders", 3, "lines were counted"), ("Margin %", 4, "average of averages"))):
        y = 42 + i * 48; ok = w[k] == g[k]
        p.text(20, y + 24, n, "grey", 14, bold=True); p.box(200, y, 130, 38, f"{w[k]:,}", "green" if ok else "red"); p.box(380, y, 130, 38, f"{g[k]:,}", "green"); p.text(560, y + 24, why, "green" if ok else "red", 13)
    p.line(20, 246, 840, 246)
    for x, w_, t, h in ((20, 130, "login", "grey"), (200, 150, "dim_customer\nregion", "blue"), (400, 130, "fact_sales", "blue"), (580, 260, "semantic model\none formula per metric", "green")): p.box(x, 266, w_, 46, t, h)
    p.arrow(150, 289, 196, 289, "orange", "filters"); p.arrow(350, 289, 396, 289, "blue", "filters"); p.arrow(530, 289, 576, 289, "green")
    return p


def dm16(m):
    p = Pic(860, 340, "The wide table reads fastest, and pays when an attribute changes")
    s = recorded("DM-16", "speed"); z = recorded("DM-16", "sizes"); c = recorded("DM-16", "change"); t = recorded("DM-16", "month")
    for x, h in ((170, "Two joins, s"), (400, "Storage, MB"), (630, "Written again, MB")): p.text(x, 28, h, "grey", 14, bold=True)
    for i, n in enumerate(("star", "snowflake", "wide")):
        y = 42 + i * 50; hue = "green" if n != "wide" else "orange"; p.text(20, y + 24, n, "grey", 14, bold=True)
        for x, v, top in ((170, s[1][i + 1], .4), (400, z[i][1], 560), (630, c[i][1], 560)):
            good = (n == "wide") == (x == 170); p.box(x, y, max(4, round(140 * v / top)), 36, "", "green" if good else "red"); p.text(x + max(4, round(140 * v / top)) + 8, y + 24, f"{v:g}" if v >= .01 else "under 0.01", "green" if good else "red", 13, bold=True)
    p.line(20, 206, 840, 206); p.text(20, 232, "One month, MB read", "grey", 14, bold=True)
    for i, r in enumerate(t):
        x = 20 + i * 275; p.box(x, 246, 260, 46, f"{r[0]}\n{r[2]:g} MB", "red" if i == 2 else "green")
    p.text(20, 322, "How you filter matters more than the shape. Star as the source; a wide table built from it, where needed.", "grey", 13, bold=True)
    return p


def sql03(m):
    p = Pic(860, 350, "Two independent one-to-many joins multiply one line into four rows")
    p.box(20, 130, 120, 60, "Line L1\n$100")
    for i in (0, 1):
        p.box(230, 60 + i * 140, 120, 50, f"Shipment S{i + 1}", "orange"); p.arrow(140, 160, 228, 85 + i * 140, "orange")
        for j in (0, 1):
            y = 28 + i * 140 + j * 66
            p.arrow(350, 85 + i * 140, 438, y + 22, "red"); p.box(440, y, 200, 44, f"S{i + 1} + refund R{j + 1}\n$100 again", "red", size=12)
    p.text(670, 120, "2 × 2 = 4 rows", "red", 17, bold=True); p.text(670, 146, "SUM = $400", "red", 17, bold=True)
    p.line(20, 300, 840, 300)
    p.text(20, 330, "Fix: total shipments and refunds per line first. Each join is then one to one: 1 row, $100.", "green", 14, bold=True)
    return p


def py11(m):
    p = Pic(860, 300, "The page and its next cursor commit in one transaction, so a crash cannot separate them")
    for x, t, h in ((20, "GET page\ntimeout 10 s", "blue"), (200, "Classify\nresult", "blue"), (380, "Validate\nor quarantine", "orange")):
        p.box(x, 60, 130, 60, t, h)
    p.arrow(150, 90, 198, 90); p.arrow(330, 90, 378, 90, "blue", "200"); p.arrow(510, 90, 566, 90)
    p.box(570, 30, 270, 120, "", "green", True); p.text(705, 50, "one transaction", "green", 13, "middle", True)
    p.box(584, 64, 114, 66, "Upsert rows\nif newer", "green"); p.box(712, 64, 114, 66, "Save next\ncursor", "green")
    p.arrow(240, 120, 240, 196, "red"); p.box(170, 200, 140, 56, "401, 403, 404\nstop at once", "red")
    p.arrow(200, 120, 90, 196, "orange"); p.box(20, 200, 140, 56, "timeout, 5xx, 429\nwait + jitter", "orange"); p.arrow(60, 200, 60, 124, "orange", dashed=True)
    p.text(570, 180, "Crash before commit: neither is saved, refetch", "grey"); p.text(570, 202, "Crash after commit: both are saved, continue", "grey")
    return p


def py18(m):
    p = Pic(860, 330, "Between target commit and checkpoint the batch is replayed; idempotence makes it harmless")
    xs = (20, 200, 380, 640)
    for x, t, h in zip(xs, ("Read batch", "Transform", "Commit target", "Advance\ncheckpoint"), ("blue", "orange", "green", "green")): p.box(x, 50, 140, 56, t, h)
    p.arrow(160, 78, 198, 78); p.arrow(340, 78, 378, 78); p.arrow(520, 78, 638, 78, "red", "crash here", width=3)
    p.text(20, 134, "Crash in this area: nothing saved, batch repeats cleanly", "grey"); p.text(580, 134, "target new, checkpoint old", "red", 13, "middle", True)
    p.line(20, 160, 840, 160)
    p.text(20, 188, "Why deletes leave a tombstone", "grey", 14, bold=True)
    p.box(20, 204, 170, 50, "batch 1: delete\nLSN 30", "blue"); p.box(20, 266, 170, 50, "batch 2: old update\nLSN 20 arrives late", "orange")
    p.arrow(190, 229, 298, 229); p.box(300, 204, 220, 50, "row kept: deleted, LSN 30", "green")
    p.arrow(190, 291, 408, 258, "orange", dashed=True); p.text(540, 234, "20 < 30: the update loses", "green", 14, bold=True); p.text(540, 296, "No tombstone: key looks new, row returns", "red", 14, bold=True)
    return p


def sp03(m):
    p = Pic(860, 330, "Each level of the storage hierarchy can skip data, if its metadata is usable")
    rows = [("Table", "90 daily partitions", "Partition filter", f"{m('SP-03:3_with_partition_predicate:scan_partitions')} of 90 partitions selected", "green"),
            ("File", "one per day", "File selection", f"{m('SP-03:3_with_partition_predicate:scan_files')} file, {m('SP-03:3_with_partition_predicate:scan_size')} on disk", "green"),
            ("Row group", "min/max statistics", "Pushed filter", "INT96 timestamps: nothing skipped", "red"),
            ("Column chunk", "projection", "ReadSchema", "payload column never read", "green")]
    for i, (a, b, c, d, h) in enumerate(rows):
        y = 24 + i * 74
        p.box(20 + i * 26, y, 210, 52, f"{a}\n{b}", "blue"); p.arrow(230 + i * 26, y + 26, 398, y + 26, h); p.box(400, y, 150, 52, c, "orange" if h == "green" else "red")
        p.arrow(550, y + 26, 588, y + 26, h); p.text(596, y + 31, d, h, 13, bold=True)
        if i: p.arrow(100 + i * 26, y - 22, 100 + i * 26, y - 2, "blue")
    return p


def sp01(m):
    p = Pic(860, 380, "Even input converges on one oversized reduce partition while the other cores wait")
    b = "SP-01:1_baseline_aqe_off:"
    p.text(20, 26, "Map stage: even input", "blue", 14, bold=True); p.text(330, 26, "Exchange: hash(customer_id) mod 32", "orange", 14, "middle", True); p.text(520, 26, "Reduce stage: 32 tasks", "red", 14, bold=True)
    for i in range(4):
        y = 44 + i * 62; p.box(20, y, 130, 44, f"map task {i + 1}\n750k rows"); p.arrow(150, y + 22, 516, 90, "red", width=3); p.arrow(150, y + 22, 516, 190 + i * 22, "blue")
    p.box(520, 48, 320, 84, f"partition with customer 0\n{m(b + 'rec_max')} rows · {m(b + 'sread_max')} MB\n{m(b + 'dur_max')} ms", "red", size=14)
    for i in range(4): p.box(520, 180 + i * 22, 320, 18, f"normal partition: median {m(b + 'rec_p50')} rows · {m(b + 'dur_p50')} ms" if i == 0 else "", "blue", size=11)
    p.line(490, 40, 490, 290, "orange"); p.text(520, 290, "31 tasks finish; three cores then sit idle", "grey")
    p.text(20, 330, "256 partitions instead of 32: the largest task still gets " + m("SP-01:2_more_partitions_256:rec_max") + " rows.", "red", 14, bold=True)
    p.text(20, 356, "One key always hashes to one partition. Only splitting the key's rows helps.", "green", 14, bold=True)
    return p


def sp02(m):
    p = Pic(860, 330, "Skew is one tall bar; memory pressure is every bar over the line")
    for x0, t, hs, hue in ((20, "Skew: one task spills", (30, 34, 28, 32, 200, 30, 33, 29), None), (450, "Pressure: every task spills", (150, 158, 146, 152, 160, 149, 155, 151), "red")):
        p.text(x0, 28, t, "grey", 15, bold=True)
        for i, h in enumerate(hs): p.box(x0 + i * 46, 250 - h, 36, h, "", hue or ("red" if h > 100 else "blue"))
        p.line(x0, 150, x0 + 372, 150, "orange")
        p.line(x0, 250, x0 + 372, 250, "grey", False)
    p.text(20, 280, "Split the hot key", "green", 14, bold=True); p.text(450, 280, "More, smaller partitions, or narrower rows", "green", 14, bold=True)
    p.text(20, 312, "Dashed line: memory available to each task. Bars show shape only; the measurements are in the table below.", "grey", 12)
    return p


def sp04(m):
    p = Pic(860, 330, "Fan-out multiplies rows at each join; aggregating first keeps the grain")
    p.text(20, 26, "Joined directly", "red", 15, bold=True); p.text(20, 190, "Aggregated to the line first", "green", 15, bold=True)
    for i, (t, h) in enumerate((("1,000,000\norder lines", "blue"), ("2,000,000\nafter shipments", "orange"), ("4,000,000\nafter refunds", "red"), ("4,040,000\nafter SCD overlap", "red"))):
        p.box(20 + i * 210, 44, 150, 56, t, h)
        if i: p.arrow(170 + (i - 1) * 210, 72, 18 + i * 210, 72, h, ("", "× 2", "× 2", "× 1.01")[i])
    p.text(20, 134, f"Sales reported: {m('SP-04:1_wrong_fanout:result0')}  (true: 100000000.00)", "red", 15, bold=True)
    for i, t in enumerate(("1,000,000\norder lines", "1,000,000\n+ shipped qty", "1,000,000\n+ refunds", "1,000,000\n+ repaired SCD")):
        p.box(20 + i * 210, 208, 150, 56, t, "green" if i else "blue")
        if i: p.arrow(170 + (i - 1) * 210, 236, 18 + i * 210, 236, "green", "1 : 1")
    p.text(20, 300, f"Sales reported: {m('SP-04:4_correct_preaggregated:result0')}", "green", 15, bold=True)
    return p


def sp05(m):
    p = Pic(860, 350, "A global window sends every row to one task; range partitioning keeps the sort parallel")
    p.text(20, 26, "row_number() over (order by …)", "red", 15, bold=True)
    for i in range(4): p.box(20, 40 + i * 26, 110, 20, f"scan {i + 1}", "blue", size=11); p.arrow(130, 50 + i * 26, 296, 90, "red")
    p.text(425, 46, "Exchange SinglePartition", "red", 12, "middle"); p.box(300, 56, 250, 68, f"1 task sorts {m('SP-05:1_global_row_number:rec_max')} rows\n{m('SP-05:1_global_row_number:dur_max')} ms", "red"); p.text(570, 94, "all other cores idle", "red", 14, bold=True)
    p.line(20, 164, 840, 164); p.text(20, 192, "Range partition, rank locally, add offsets", "green", 15, bold=True)
    for i in range(4):
        y = 208 + i * 32; p.box(20, y, 110, 24, f"scan {i + 1}", "blue", size=11); p.arrow(130, y + 12, 236, y + 12, "orange"); p.box(240, y, 170, 24, f"range {i + 1}: sort, rank", "green", size=11); p.arrow(410, y + 12, 556, 262, "green")
    p.box(560, 228, 270, 68, "global rank = local rank\n+ rows in earlier ranges", "green")
    return p


def sql24(m):
    p = Pic(860, 300, "Equal totals can hide four breaks that cancel out")
    p.box(20, 30, 180, 56, "Payments\n$315.00"); p.box(660, 30, 180, 56, "Settlements\n$315.00"); p.arrow(200, 58, 656, 58, "green", "totals match: difference $0")
    for i, (t, d, h) in enumerate((("O2", "−5", "red"), ("O3", "+5", "red"), ("O4", "+25 not settled", "red"), ("O5", "−25 no payment", "red"), ("O6", "0 (split 20 + 20)", "green"))):
        p.box(20 + i * 166, 130, 150, 60, f"{t}\n{d}", h)
    p.text(20, 232, "Net: −5 + 5 + 25 − 25 = $0", "grey", 16, bold=True); p.text(20, 264, "Gross: 5 + 5 + 25 + 25 = $60 in four orders", "red", 16, bold=True)
    return p


def bi01(m):
    p = Pic(860, 320, "Three complaints, two real errors and one missing definition")
    for i, (a, b, c, h) in enumerate((("Net sales: 195 or 185", "refund counted when issued,\nor against the original sale", "Two metrics: name both", "orange"), ("AOV: 63.33 or 68.75", "average of regional averages\ngives small regions equal weight", "Total sales ÷ total orders", "red"), ("Category: 345 or 275", "one product in two categories\nis counted twice", "Weights that add up to 1", "red"))):
        y = 24 + i * 98
        p.box(20, y, 220, 66, a, h, size=15); p.arrow(240, y + 33, 296, y + 33, h); p.box(300, y, 260, 66, "\n".join(b.split("\n")), "grey"); p.arrow(560, y + 33, 596, y + 33, "green"); p.box(600, y, 240, 66, c, "green", size=14)
    return p


def case02(m):
    p = Pic(860, 330, "The same upgrade is churn per subscription and expansion per customer")
    p.text(20, 28, "Customer C1, 10 March", "grey", 15, bold=True)
    p.box(20, 44, 200, 54, "Subscription S1 ends\n$100 a month", "blue"); p.box(20, 116, 200, 54, "Subscription S2 starts\n$250 a month", "blue")
    p.arrow(220, 71, 316, 71, "red"); p.arrow(220, 143, 316, 143, "red")
    p.box(320, 44, 220, 54, "churn −100", "red", size=15); p.box(320, 116, 220, 54, "new +250", "red", size=15)
    p.text(560, 98, "Classified per subscription:", "red", 14, bold=True); p.text(560, 118, "net +150, wrong story", "red", 14)
    p.line(20, 196, 840, 196)
    p.box(20, 226, 200, 60, "Sum to customer first\nC1: 100, then 250", "orange"); p.arrow(220, 256, 316, 256, "green"); p.box(320, 226, 220, 60, "expansion +150", "green", size=15)
    p.text(560, 252, "Classified per customer:", "green", 14, bold=True); p.text(560, 272, "net +150, right story", "green", 14)
    return p


def case03(m):
    p = Pic(860, 330, "Three touches claim one $100 sale; a rule picks one winner")
    for i, (t, h) in enumerate((("search click\n1 March", "blue"), ("social click\n3 March, 09:00", "blue"), ("display view\n3 March, 20:00", "blue"))):
        p.box(20 + i * 200, 40, 170, 56, t, h); p.arrow(105 + i * 200, 96, 660 if i == 2 else 640 - (2 - i) * 6, 150, "orange", dashed=True)
    p.line(20, 24, 840, 24, "grey", False); p.text(840, 18, "time", "grey", 12, "end"); p.box(650, 40, 190, 56, "conversion V1\n4 March, $100", "green")
    p.box(560, 152, 280, 50, "every touch claims it: 3 × $100", "red", size=14)
    p.text(20, 178, "Join every touch in the window", "red", 15, bold=True)
    p.line(20, 222, 840, 222)
    p.text(20, 258, "Order by: click before view, then latest, then id", "green", 15, bold=True)
    p.box(560, 238, 280, 50, "social gets $100, once", "green", size=14)
    p.text(20, 310, "No eligible touch: keep the sale as “unattributed”, so the total never changes.", "grey", 14)
    return p


def case05(m):
    p = Pic(860, 340, "One 31 March, two correct balances: when it counts and when we knew")
    p.line(60, 250, 840, 250, "grey", False); p.text(840, 270, "value date in March", "grey", 12, "end")
    x = lambda d: 60 + (d - 1) * 25
    for a, b, h, t, hue in ((1, 8, 150, "1,000\n7 days", "blue"), (8, 10, 135, "900", "orange"), (10, 32, 75, "500, for 22 days", "blue")):
        p.box(x(a), 250 - h, (b - a) * 25 - 2, h, t, hue)
    p.arrow(x(9), 40, x(9), 112, "red"); p.text(x(9) + 12, 44, "−100, value date 8 March, booked 2 April", "red", 14, bold=True)
    p.text(x(9) + 12, 66, "As reported on 1 April: 600.  As known today: 500.", "grey", 14)
    p.text(60, 296, "Account A1. Average daily balance weights each bar by its width in days.", "green", 14, bold=True)
    p.text(60, 320, "Quiet accounts have no new bar, but their last one continues. Never drop them.", "grey", 14)
    return p


def case13(m):
    p = Pic(860, 330, "A daily total lets the first payment see the fraud that comes later")
    p.line(20, 130, 840, 130, "grey", False)
    for x, t, h in ((40, "T1  10:00\n$20", "blue"), (230, "T2  10:05\n$30", "blue"), (400, "T3  10:05\n$40", "blue"), (680, "T4  23:00\n$500 fraud", "red")):
        p.box(x, 50, 140, 54, t, h); p.line(x + 70, 104, x + 70, 130, "grey", False)
    p.text(315, 38, "same instant: neither is history for the other", "orange", 12)
    p.arrow(750, 150, 114, 150, "red", dashed=True); p.text(20, 178, "Wrong: T1 uses the day's total, 4 payments and $590", "red", 15, bold=True)
    p.line(20, 200, 840, 200)
    p.box(40, 222, 640, 40, "24 hours before T4, ending just before it: T1, T2, T3 = 3 payments, $90", "green", size=14); p.arrow(680, 242, 746, 242, "green"); p.text(752, 247, "T4 scored", "green", 14, bold=True)
    p.text(20, 300, "Labels have their own clock: T4 became known as fraud on 25 March, weeks after the payment.", "grey", 14)
    return p


def case18(m):
    p = Pic(860, 330, "A short play inside a long one hides the overlap from lag()")
    x = lambda minute: 90 + minute * 4.6                    # minute 0 = 20:00
    for y, (n, a, b, h) in zip((30, 66, 102, 138, 174), (("S1", 0, 60, "blue"), ("S2", 30, 90, "blue"), ("S3", 45, 50, "orange"), ("S4", 80, 100, "red"), ("S5", 120, 150, "blue"))):
        p.text(30, y + 19, n, "grey", 14, bold=True); p.box(round(x(a), 1), y, round((b - a) * 4.6, 1), 26, "", h)
    p.text(345, 120, "inside S2; ends 20:50", "orange", 13); p.text(565, 156, "lag sees 20:50: “gap”", "red", 13, bold=True)
    p.line(round(x(90), 1), 24, round(x(90), 1), 214); p.text(round(x(90), 1) + 6, 34, "running max(end) = 21:30", "green", 13, bold=True)
    p.text(30, 245, "Result", "grey", 14, bold=True); p.box(90, 226, 460, 30, "20:00 to 21:40 = 100 min", "green"); p.box(round(x(120), 1), 226, 138, 30, "30 min", "green")
    p.text(90, 290, "Stream minutes 175.  With lag() 140.  Viewing minutes 130.", "grey", 15, bold=True)
    return p


def rows(p, x, y, widths, data, hues=None, h=30, size=13):
    """A small table made of boxes; the first row is the header."""
    for i, row in enumerate(data):
        cx = x
        for w, cell in zip(widths, row):
            p.box(cx, y + i * h, w, h, str(cell), "grey" if i == 0 else (hues or {}).get(i, "blue"), size=size); cx += w


def sql02(m):
    p = Pic(860, 330, "ON decides what matches; WHERE decides what survives")
    p.text(20, 30, "LEFT JOIN, then WHERE status = 'paid'", "red", 15, bold=True)
    rows(p, 20, 44, (90, 110, 150), (("customer", "status", "test"), ("1", "paid", "true"), ("2", "NULL", "unknown: removed"), ("3", "paid", "true"), ("4", "NULL", "unknown: removed")), {2: "red", 4: "red"})
    p.text(470, 30, "LEFT JOIN … ON … AND status = 'paid'", "green", 15, bold=True)
    rows(p, 470, 44, (90, 110, 150), (("customer", "match", "paid orders"), ("1", "yes", "1"), ("2", "none", "0"), ("3", "yes", "1"), ("4", "none", "0")), {i: "green" for i in range(1, 5)})
    p.line(20, 220, 840, 220)
    p.text(20, 252, "id NOT IN (1, 3, NULL)", "red", 15, bold=True); p.text(20, 276, "= id <> 1 and id <> 3 and unknown, so it is never true: no rows, no error.", "grey", 14)
    p.text(20, 308, "NOT EXISTS looks for a match. NULL never matches, so customers 2 and 4 come back.", "green", 14, bold=True)
    return p


def sql04(m):
    p = Pic(860, 310, "On 10 March, seven rows reach back to 1 March; seven days do not")
    x = lambda d: 40 + (d - 1) * 80
    for d in range(1, 11):
        v = {1: "100", 2: "80", 5: "20", 10: "60"}.get(d); p.box(x(d), 70, 70, 50, f"{d} March\n{v}" if v else f"{d} March", "blue" if v else "grey", dashed=not v, size=12)
    p.text(40, 48, "Days without a sale have no row (dashed)", "grey", 13)
    p.box(x(1), 150, 790, 34, "ROWS 6 PRECEDING: takes all four rows = 260", "red", size=14)
    p.box(x(4), 200, 550, 34, "RANGE INTERVAL 6 DAY PRECEDING: 4 to 10 March = 80", "green", size=14)
    p.text(40, 272, "The two versions agree only when every day has exactly one row.", "grey", 14, bold=True)
    return p


def sql05(m):
    p = Pic(860, 310, "One maximum per column builds a row that never existed")
    rows(p, 20, 40, (150, 100, 100, 110), (("C1 versions", "city", "phone", "sequence"), ("1 March", "Oslo", "111", "101"), ("5 March", "Bergen", "(removed)", "140")))
    p.text(20, 28, "What the source said", "grey", 14, bold=True)
    p.arrow(480, 70, 556, 70, "red"); p.arrow(480, 100, 556, 210, "green")
    p.text(560, 28, "max() per column", "red", 14, bold=True); rows(p, 560, 40, (140, 140), (("city", "phone"), ("Oslo", "111")), {1: "red"})
    p.text(560, 122, "Old city, old phone: nobody ever", "red", 13); p.text(560, 140, "had this record on 5 March", "red", 13)
    p.text(560, 182, "Whole row, highest sequence", "green", 14, bold=True); rows(p, 560, 194, (140, 140), (("city", "phone"), ("Bergen", "(removed)")), {1: "green"})
    p.text(20, 190, "Order by the source's sequence,", "grey", 14, bold=True); p.text(20, 210, "then a unique column.", "grey", 14, bold=True)
    p.text(20, 246, "Arrival time lets late, old versions win.", "red", 14); p.text(20, 268, "updated_at alone has ties.", "red", 14)
    return p


def sql09(m):
    p = Pic(860, 330, "Counted alone, 4 of 5 buy. Followed in order within 7 days, 1 of 5 does")
    for y, (t, v, h) in zip((40, 176), (("Each step alone", (5, 4, 4), "red"), ("In order, in 7 days", (5, 3, 1), "green"))):
        p.text(20, y - 8, t, h, 15, bold=True)
        for i, (s, n) in enumerate(zip(("view", "cart", "buy"), v)): p.box(20, y + i * 34, 70 * n, 30, f"{s}: {n}", h)
    p.text(430, 50, "Who the first count includes", "grey", 15, bold=True)
    for i, (u, t) in enumerate((("U3", "cart before the view"), ("U4", "bought 19 days later"), ("U5", "bought without a view"))): p.box(430, 64 + i * 40, 60, 32, u, "orange"); p.text(504, 85 + i * 40, t, "orange", 14)
    p.text(430, 214, "Cohorts", "grey", 15, bold=True)
    rows(p, 430, 226, (110, 90, 90, 110), (("signed up", "month 0", "month 1", "month 2"), ("March", "100%", "not yet", "not yet")), {1: "grey"}); p.text(430, 312, "“Not yet” is empty, never zero.", "green", 14, bold=True)
    return p


def sql18(m):
    p = Pic(860, 330, "One row per key, a version guard and a tombstone make MERGE repeatable")
    p.text(20, 28, "Batch", "grey", 14, bold=True); p.text(330, 28, "Rule", "grey", 14, bold=True); p.text(640, 28, "Target", "grey", 14, bold=True)
    for i, (a, b, c, h) in enumerate((("A: versions 2 and 3", "one row per key: keep 3", "A shipped, v3", "green"), ("B: version 4", "4 is not newer than 5: skip", "B paid, v5", "orange"),
                                      ("C: insert, version 1", "not in target: insert", "C new, v1", "green"), ("D: delete, version 2", "never seen: store a tombstone", "D deleted, v2", "green"))):
        y = 40 + i * 52; p.box(20, y, 200, 40, a); p.arrow(220, y + 20, 326, y + 20); p.box(330, y, 230, 40, b, h); p.arrow(560, y + 20, 636, y + 20, h); p.box(640, y, 200, 40, c, h)
    p.line(20, 254, 840, 254)
    p.text(20, 284, "Later: D's original insert, version 1, arrives. 1 is not newer than 2, so D stays deleted.", "green", 14, bold=True)
    p.text(20, 310, "Without the tombstone there is nothing to compare with, and the deleted record returns.", "red", 14)
    return p


def py01(m):
    p = Pic(860, 330, "A waiting thread releases the GIL; a calculating thread keeps it")
    for y0, title, hue in ((40, "Waiting for the network: overlaps", "green"), (186, "Pure Python calculation: takes turns", "red")):
        p.text(20, y0 - 10, title, hue, 15, bold=True)
        for t in range(3): p.text(20, y0 + 22 + t * 36, f"thread {t + 1}", "grey", 13)
    for t in range(3): p.box(100 + t * 24, 44 + t * 36, 20, 26, "", "orange"); p.box(122 + t * 24, 44 + t * 36, 240, 26, "waiting, lock released", "green", dashed=True, size=12)
    for k in range(9): t = k % 3; p.box(100 + k * 60, 190 + t * 36, 56, 26, "runs", "red", size=12)
    p.text(480, 74, "One after another", "grey", 13); p.text(620, 74, f"{m('PY-01:wait_serial:median')} s", "grey", 15, bold=True); p.text(480, 98, "4 threads", "green", 13); p.text(620, 98, f"{m('PY-01:wait_threads:median')} s", "green", 15, bold=True)
    p.text(680, 200, f"Serial {m('PY-01:cpu_serial:median')} s", "grey", 15, bold=True); p.text(680, 226, f"4 threads {m('PY-01:cpu_threads:median')} s", "red", 15, bold=True); p.text(680, 252, f"4 processes {m('PY-01:cpu_processes:median')} s", "green", 15, bold=True)
    return p


def py04(m):
    p = Pic(860, 300, "A chain of generators holds one chunk, whatever the file size")
    p.text(20, 28, "List: everything first, then write", "red", 15, bold=True)
    p.box(20, 42, 140, 56, "file\n40 GB", "grey"); p.arrow(160, 70, 226, 70, "red"); p.box(230, 42, 360, 56, "all rows in memory", "red"); p.arrow(590, 70, 656, 70, "red"); p.box(660, 42, 180, 56, "write")
    p.line(20, 126, 840, 126)
    p.text(20, 154, "Generators: the writer asks for the next chunk", "green", 15, bold=True)
    p.box(20, 170, 140, 56, "file\n40 GB", "grey"); p.arrow(160, 198, 226, 198, "green"); p.box(230, 170, 130, 56, "parse\n1 row", "green"); p.arrow(360, 198, 416, 198, "green"); p.box(420, 170, 170, 56, "batched\n1,000 rows", "green"); p.arrow(590, 198, 656, 198, "green"); p.box(660, 170, 180, 56, "write")
    p.text(20, 266, "A generator can be read once. Count while you write, never before.", "orange", 14, bold=True)
    return p


def py09(m):
    p = Pic(860, 310, "The local day of 8 March 2026 in New York lasts 23 hours")
    x = lambda h: 60 + h * 28
    p.text(60, 34, "Hours after local midnight on 8 March", "grey", 13)
    p.box(x(0), 50, 2 * 28, 44, "0–2", "blue"); p.box(x(2), 50, 21 * 28, 44, "03:00 to 24:00 (clocks jump from 2 to 3)", "blue"); p.box(x(23), 50, 5 * 28, 44, "9 March", "grey")
    p.arrow(x(23), 140, x(23), 98, "green"); p.text(x(23) - 8, 158, "next local midnight: 23 hours", "green", 14, "end", True)
    p.arrow(x(24), 200, x(24), 98, "red"); p.text(x(24) - 8, 206, "start + 24 hours: takes an hour of 9 March", "red", 14, "end", True)
    p.line(60, 226, 840, 226)
    p.text(60, 256, "$100 / 3", "grey", 15, bold=True)
    for i, (t, h) in enumerate((("33.34", "orange"), ("33.33", "blue"), ("33.33", "blue"))): p.box(150 + i * 100, 236, 90, 34, t, h)
    p.text(460, 258, "= 100.00. The spare cent is given out by rule.", "green", 14, bold=True)
    return p


def py17(m):
    p = Pic(860, 320, "A full queue stops the reader; a gap stops the checkpoint")
    p.box(20, 40, 150, 60, "reader\n10 million ids"); p.arrow(170, 70, 246, 70, label="put waits"); p.box(250, 40, 180, 60, "queue\nat most 16", "orange")
    for i in range(3): p.arrow(430, 70, 516, 50 + i * 26 - 4, "blue"); 
    p.box(520, 34, 130, 72, "8 workers\nfetch, write", "blue"); p.arrow(650, 70, 696, 70); p.box(700, 40, 140, 60, "target\nkeyed by id", "green")
    p.line(20, 136, 840, 136); p.text(20, 166, "Finished ids", "grey", 15, bold=True)
    for i in range(10):
        h = "green" if i < 6 else "red" if i == 6 else "orange"; p.box(20 + i * 70, 180, 62, 40, f"{i}\n{'done' if i != 6 else 'running'}", h, size=12)
    p.arrow(20 + 6 * 70 - 4, 268, 20 + 6 * 70 - 4, 224, "green"); p.text(20 + 6 * 70 - 14, 274, "safe checkpoint: 6 is next", "green", 14, "end", True)
    p.arrow(20 + 10 * 70 - 4, 296, 20 + 10 * 70 - 4, 224, "red"); p.text(20 + 10 * 70 - 14, 302, "highest id: would lose 6", "red", 14, "end", True)
    return p


def py23(m):
    p = Pic(860, 310, "A UDF sends every row to Python and back; a built-in stays in the JVM")
    for y, (t, mid, h, k) in zip((40, 126, 212), (("Python UDF", "Python process\none value at a time", "red", "1_python_udf"), ("pandas UDF", "Python process\nArrow batches", "orange", "2_pandas_udf"), ("Built-in", "", "green", "3_built_in"))):
        p.text(20, y + 34, t, h, 15, bold=True); p.box(130, y, 170, 60, "Spark JVM\nscan")
        if mid: p.arrow(300, y + 20, 366, y + 20, h); p.arrow(370, y + 42, 304, y + 42, h); p.box(370, y, 190, 60, mid, h)
        else: p.box(370, y, 190, 60, "compiled with the scan\nno transfer", h, dashed=True)
        p.text(600, y + 36, f"{m(f'PY-23:{k}:median')} s", h, 20, bold=True)
    p.text(700, 74, "3 million rows,", "grey", 13); p.text(700, 92, "4 local cores", "grey", 13)
    return p


def de02(m):
    p = Pic(860, 310, "One OR removes the equality key, and the join compares every pair")
    p.text(20, 28, "email = email OR phone = phone", "red", 15, bold=True)
    p.box(20, 42, 150, 54, "leads\n20,000"); p.box(20, 104, 150, 54, "people\n60,000"); p.arrow(170, 69, 256, 94, "red"); p.arrow(170, 131, 256, 106, "red")
    p.box(260, 68, 250, 62, "BroadcastNestedLoopJoin\n1.2 billion comparisons", "red"); p.text(530, 104, f"{m('DE-02:1_or_join:median')} s", "red", 20, bold=True)
    p.line(20, 178, 840, 178)
    p.text(20, 206, "Two equality joins, then UNION", "green", 15, bold=True)
    p.box(20, 220, 210, 34, "join on email", "green"); p.box(20, 262, 210, 34, "join on phone", "green"); p.arrow(230, 237, 316, 252, "green"); p.arrow(230, 279, 316, 264, "green")
    p.box(320, 230, 190, 56, "UNION\nremoves pairs found twice", "green", size=12); p.text(530, 264, f"{m('DE-02:2_union_of_two_equality_joins:median')} s", "green", 20, bold=True)
    return p


def de05(m):
    p = Pic(860, 320, "What each join moves, and what it must hold in memory")
    data = (("Sort-merge", "shuffle both", "sort both; can spill", "blue", "1_sort_merge"), ("Shuffled hash", "shuffle both", "hash table per partition", "orange", "2_shuffled_hash"), ("Broadcast hash", "copy the small side", "hash table per executor", "green", "3_broadcast_hash"))
    for x, t in ((20, "Join"), (210, "Moves"), (430, "Memory"), (690, "Measured")): p.text(x, 30, t, "grey", 14, bold=True)
    for i, (a, b, c, h, k) in enumerate(data):
        y = 44 + i * 66; p.box(20, y, 170, 52, a, h); p.box(210, y, 200, 52, b, h); p.box(430, y, 240, 52, c, h); p.text(690, y + 24, f"{m(f'DE-05:{k}:median')} s", h, 17, bold=True); p.text(690, y + 44, f"{m(f'DE-05:{k}:shuffle_write')} MB shuffled", h, 13)
    p.text(20, 268, "Same query, same result: 12 million fact rows, 300,000 dimension rows.", "grey", 14)
    p.text(20, 294, "No equality in the condition? None of these is possible: nested loop.", "red", 14, bold=True)
    return p


def de07(m):
    p = Pic(860, 330, "coalesce(1) makes the expensive step before it run in one task")
    p.text(20, 28, "coalesce(1): no shuffle, so one task does everything", "red", 15, bold=True)
    p.box(20, 42, 130, 90, "many input\npartitions", "grey"); p.arrow(150, 87, 216, 87, "red"); p.box(220, 60, 340, 54, "read + calculate + write\n1 task", "red"); p.text(590, 94, f"{m('DE-07:1_coalesce_1:median')} s", "red", 20, bold=True)
    p.line(20, 156, 840, 156)
    p.text(20, 184, "repartition(1): a shuffle separates the two steps", "green", 15, bold=True)
    p.box(20, 198, 130, 104, "many input\npartitions", "grey")
    for i in range(4): p.arrow(150, 250, 216, 210 + i * 26, "green"); p.box(220, 198 + i * 27, 170, 23, "calculate", "green", size=12)
    p.arrow(390, 250, 456, 250, "orange", "shuffle"); p.box(460, 224, 100, 52, "write\n1 task", "green"); p.text(590, 256, f"{m('DE-07:2_repartition_1:median')} s", "green", 20, bold=True)
    return p


def de08(m):
    p = Pic(860, 320, "A cache pays from the second use; before that it only costs")
    for x, u, t in ((20, "1_use", "Used once"), (440, "4_uses", "Used four times")):
        p.text(x, 30, t, "grey", 15, bold=True); a, b = (float(m(f"DE-08:{u}_{k}:median")) for k in ("no_cache", "cache")); s = 250 / max(float(m("DE-08:4_uses_no_cache:median")), 1)
        p.box(x, 44, max(round(a * s), 6), 40, "", "red" if u == "4_uses" else "green"); p.text(x + max(round(a * s), 6) + 10, 70, f"no cache {a:.2f} s", "grey", 14)
        p.box(x, 94, max(round(b * s), 6), 40, "", "green" if u == "4_uses" else "red"); p.text(x + max(round(b * s), 6) + 10, 120, f"cache {b:.2f} s", "grey", 14)
    p.line(20, 164, 840, 164)
    p.text(20, 194, "Without a cache, every action walks back to the source", "grey", 15, bold=True)
    p.box(20, 210, 110, 40, "source"); p.arrow(130, 230, 176, 230); p.box(180, 210, 160, 40, "expensive step", "orange")
    for i in range(3): p.arrow(340, 230, 416, 222 + i * 32, "orange"); p.box(420, 208 + i * 32, 120, 28, f"action {i + 1}", size=12)
    p.text(570, 222, "A random or time-based column", "red", 14, bold=True); p.text(570, 242, "can differ between actions.", "red", 14); p.text(570, 270, "A cache may be evicted, so it", "red", 14); p.text(570, 290, "doesn't guarantee one version.", "red", 14)
    return p


def de16(m):
    p = Pic(860, 330, "The watermark follows the newest event, 10 minutes behind")
    x = lambda mn: 40 + mn * 13
    for w in range(4): p.box(x(w * 10), 40, 128, 40, f"window 10:{w}0", "green" if w == 0 else "grey", dashed=w > 0)
    p.box(x(21) - 7, 100, 14, 24, "", "blue"); p.text(x(21) + 12, 117, "e, 10:21: the newest event so far", "blue", 14)
    p.arrow(x(21) - 8, 112, x(11) + 4, 112, "orange", "10 min"); p.line(x(11), 30, x(11), 246, "orange"); p.text(x(11) + 6, 262, "watermark 10:11", "orange", 14, bold=True)
    p.box(x(7) - 7, 150, 14, 24, "", "red"); p.text(x(11) + 10, 167, "f, 10:07: its window ended at 10:10, before the watermark. Dropped", "red", 14)
    p.box(x(14) - 7, 194, 14, 24, "", "green"); p.text(x(14) + 14, 211, "g, 10:14: its window is still open. Counted", "green", 14)
    p.text(40, 296, "The test is the end of the window, not the time of the event. A window is sent once, after the watermark passes its end.", "grey", 13)
    p.text(40, 318, "The clock on the wall plays no part: without new events, nothing moves.", "grey", 13)
    return p


def recorded(case, name):
    """Rows of a table that a lab wrote, for drawings that show counts instead of timings."""
    import json
    from pathlib import Path
    return json.loads((Path(__file__).parent / "evidence" / case / "tables.json").read_text())[f"{case}:{name}"]["rows"]


def sql08(m):
    p = Pic(860, 320, "Compare with the furthest end so far, not with the previous row")
    x = lambda h: 40 + (h - 10) * 160
    p.text(40, 28, "Five alarms, 10:00 to 14:30", "grey", 14, bold=True)
    for a, b, y, t in ((10, 12, 42, "1"), (10.5, 10.75, 78, "2"), (11.5, 11.83, 78, "3"), (14, 14.17, 42, "4"), (14.17, 14.5, 42, "5")): p.box(x(a), y, round((b - a) * 160), 28, t, "blue", size=12)
    p.line(20, 124, 840, 124)
    p.text(40, 152, "Previous end: 10:45 is before 11:30, so a new island. Wrong", "red", 14, bold=True)
    p.box(x(10), 164, 320, 28, "120", "red", size=12); p.box(x(11.5), 196, 53, 28, "20", "red", size=12); p.box(x(14), 164, 80, 28, "30", "red", size=12); p.text(772, 196, "170 min", "red", 17, bold=True)
    p.text(40, 256, "Furthest end so far: 12:00. Alarm 3 is inside", "green", 14, bold=True)
    p.box(x(10), 268, 320, 28, "120", "green", size=12); p.box(x(14), 268, 80, 28, "30", "green", size=12); p.text(772, 288, "150 min", "green", 17, bold=True)
    return p


def sql10(m):
    p = Pic(860, 320, "Valid at that moment, or known at that moment: two correct answers")
    x = lambda h: 60 + (h - 8) * 70
    p.text(60, 28, "EUR rates on 2 March", "grey", 14, bold=True)
    p.box(x(8), 42, 70, 40, "1.10", "grey"); p.box(x(9), 42, 210, 40, "1.15, valid from 09:00", "blue"); p.box(x(12), 42, 490, 40, "1.20, valid from 12:00", "blue")
    for h in (8, 9, 10, 12, 18): p.text(x(h), 104, f"{h}:00", "grey", 12, "middle")
    p.arrow(x(10), 162, x(10), 112, "green"); p.text(x(10) - 6, 180, "P1 paid 10:00", "grey", 14, "middle", True)
    p.arrow(x(12), 162, x(12), 112, "green"); p.text(x(12) + 8, 180, "P2 paid exactly 12:00", "grey", 14, "start", True)
    p.arrow(x(18), 162, x(18), 112, "orange"); p.text(x(18), 180, "1.15 is published", "orange", 14, "middle", True)
    p.line(20, 204, 840, 204)
    rows(p, 60, 216, (300, 180, 180), (("rate used", "P1", "P2"), ("valid then", "1.15", "1.20"), ("known then", "1.10", "1.10")), {1: "green", 2: "orange"})
    return p


def sql11(m):
    p = Pic(860, 330, "One changed row must become two source rows: one closes, one inserts")
    p.text(20, 28, "Source", "grey", 14, bold=True); p.text(330, 28, "MERGE", "grey", 14, bold=True); p.text(560, 28, "Dimension", "grey", 14, bold=True)
    p.box(20, 90, 130, 48, "C1: East\n10 March")
    p.arrow(150, 106, 196, 64, "blue"); p.arrow(150, 122, 196, 164, "blue")
    p.box(200, 40, 100, 48, "key C1", "orange"); p.box(200, 140, 100, 48, "key NULL", "orange")
    p.arrow(300, 64, 326, 64, "orange"); p.arrow(300, 164, 326, 164, "orange")
    p.box(330, 40, 180, 48, "matches: close", "green"); p.box(330, 140, 180, 48, "no match: insert", "green")
    p.arrow(510, 64, 556, 64, "green"); p.arrow(510, 164, 556, 164, "green")
    p.box(560, 40, 280, 48, "West\n1 January to 10 March", "grey"); p.box(560, 140, 280, 48, "East\nfrom 10 March", "green")
    p.line(20, 214, 840, 214); p.text(20, 242, "Late change, 15 February: split the middle", "orange", 14, bold=True)
    p.box(20, 258, 260, 48, "West\n1 January to 15 February", "grey"); p.box(280, 258, 260, 48, "North\n15 February to 10 March", "orange"); p.box(540, 258, 300, 48, "East\nfrom 10 March", "green")
    return p


def sql16(m):
    p = Pic(860, 330, "Nothing was overwritten, and one total is still wrong")
    p.box(20, 40, 130, 60, "version 1\nsum = 300", "grey")
    p.arrow(150, 56, 216, 56, "blue"); p.arrow(150, 84, 216, 150, "blue")
    p.box(220, 34, 250, 44, "quick job: insert total 300"); p.box(220, 130, 250, 44, "slow job: insert total 300", "orange")
    p.arrow(470, 56, 556, 56, "green", "commits"); p.box(560, 34, 280, 44, "version 2: one total", "green")
    p.arrow(470, 152, 556, 122, "red"); p.arrow(470, 152, 556, 182, "red")
    p.box(560, 100, 280, 44, "Delta: refuses, data was read", "green"); p.box(560, 160, 280, 44, "Iceberg: commits, two totals", "red")
    p.line(20, 226, 840, 226)
    p.text(20, 254, "Conflicts are found per file", "grey", 14, bold=True)
    for i, (t, r, h) in enumerate((("two appends", "both commit", "green"), ("two rows, one file", "one fails", "orange"), ("insert-only merge, same key", "Iceberg: key twice", "red"))): p.box(20 + i * 275, 268, 270, 46, f"{t}\n{r}", h)
    return p


def sql19(m):
    p = Pic(860, 330, "Load time finds the change; event time says which day to rebuild")
    p.text(20, 28, "Loaded since the last run", "grey", 14, bold=True); p.text(400, 28, "Affected days", "grey", 14, bold=True); p.text(640, 28, "Rebuilt from latest versions", "grey", 14, bold=True)
    for i, (t, d, h) in enumerate((("late sale, 30", 0, "orange"), ("correction, 50 to 40", 1, "orange"), ("same timestamp as the mark, 25", 1, "orange"), ("new sale, 70", 2, "blue"))):
        y = 44 + i * 46; p.box(20, y, 270, 36, t, h); p.arrow(290, y + 18, 396, 64 + d * 62, h)
    for i, (d, old, new) in enumerate((("1 March", 100, 130), ("2 March", 50, 65), ("3 March", "–", 70))):
        y = 44 + i * 62; p.box(400, y, 140, 40, d, "grey"); p.arrow(540, y + 20, 636, y + 20, "green"); p.box(640, y, 200, 40, f"{old} → {new}", "green")
    p.line(20, 246, 840, 246)
    p.text(20, 276, "Mark on the sales date: only 3 March is right.", "red", 14, bold=True)
    p.text(20, 304, "Adding the new rows: 2 March becomes 50 + 40 = 90, and the 25 is missing.", "red", 14, bold=True)
    return p


def py06(m):
    p = Pic(860, 320, "A plausible wrong number is worse than an error")
    d = recorded("PY-06", "amounts"); pick = [d[i] for i in (1, 3, 4, 6)]
    p.text(20, 30, "Text", "grey", 14, bold=True); p.text(230, 30, "Remove what is unknown", "red", 14, bold=True); p.text(560, 30, "Match what is allowed", "green", 14, bold=True)
    for i, r in enumerate(pick):
        y = 44 + i * 56; p.box(20, y, 150, 42, r[0]); p.arrow(170, y + 21, 226, y + 21, "red"); p.box(230, y, 210, 42, r[2], "red"); p.box(560, y, 210, 42, r[3], "green" if r[3] != "rejected" else "orange")
        p.line(440, y + 21, 560, y + 21, "grey")
    p.text(20, 296, "(45.00) is a refund. Read as a sale, it makes the total wrong by 90.", "red", 14, bold=True)
    return p


def py08(m):
    p = Pic(860, 330, "Content can't tell a repeat from a second, equal event; an id can")
    p.text(20, 28, "What happened", "grey", 14, bold=True); p.text(300, 28, "Key from the content", "red", 14, bold=True); p.text(590, 28, "Key from the source", "green", 14, bold=True)
    for i, (t, a, ha, b, hb) in enumerate((("coffee, sent once\nid e1", "new", "green", "new", "green"), ("same message again\nid e1", "duplicate", "green", "duplicate", "green"), ("second coffee\nid e2", "duplicate: lost", "red", "new", "green"), ("changed amount\nid e1", "new: counted twice", "red", "conflict: report", "orange"))):
        y = 42 + i * 58; p.box(20, y, 220, 46, t); p.box(300, y, 220, 46, a, ha); p.box(590, y, 220, 46, b, hb); p.arrow(240, y + 23, 296, y + 23, "blue")
    p.text(20, 304, "And never hash() for a stored key: it differs in every Python process.", "red", 14, bold=True)
    return p


def py15(m):
    d = recorded("PY-15", "mutants")
    p = Pic(860, 330, "Put bugs in on purpose: every line ran, and nothing was checked")
    p.text(460, 28, "Suite with mocks", "red", 14, "middle", True); p.text(700, 28, "Suite with a fake store", "green", 14, "middle", True)
    for i, r in enumerate(d):
        y = 42 + i * 46; p.text(20, y + 24, r[0].replace(" instead of the saved cursor", ""), "grey", 14); p.box(370, y, 180, 36, r[1], "red" if r[1] == "missed" else "green"); p.box(610, y, 180, 36, r[2], "red" if r[2] == "missed" else "green")
    p.line(20, 280, 840, 280)
    p.text(20, 308, "Coverage: 100% on the left as well.", "red", 15, bold=True); p.text(370, 308, "Check what is stored, not which methods were called.", "green", 14, bold=True)
    return p


def py20(m):
    d = recorded("PY-20", "changes"); hue = {"passes": "red", "blocked": "green", "ok": "green", "warn": "orange", "breaking": "green"}
    p = Pic(860, 340, "Two gates, one set of changes: the silent ones pass the first")
    p.text(440, 28, "Names and types", "grey", 14, "middle", True); p.text(690, 28, "Contract", "grey", 14, "middle", True)
    for i, r in enumerate(d):
        y = 42 + i * 44; first = "green" if r[2] == "ok" else hue[r[1]]
        p.text(20, y + 23, r[0], "grey", 14); p.box(350, y, 180, 34, r[1], first); p.box(600, y, 180, 34, {"breaking": "stopped", "warn": "needs a yes", "ok": "passes"}[r[2]], hue[r[2]])
    p.text(20, 326, "Red: passes, although readers will be wrong without an error.", "red", 14, bold=True)
    return p


def py21(m):
    p = Pic(860, 320, "An offset counts from the start; a cursor remembers where it was")
    def line(y, ids, hues): 
        for i, n in enumerate(ids): p.box(150 + i * 62, y, 54, 34, str(n), hues(n), size=13)
    p.text(20, 52, "Page 1 is read", "grey", 14, bold=True); line(30, range(1, 10), lambda n: "green" if n < 5 else "blue")
    p.text(20, 98, "Order 1 is deleted", "grey", 14, bold=True)
    p.line(20, 118, 840, 118)
    p.text(20, 156, "offset = 4", "red", 15, bold=True); line(134, range(2, 10), lambda n: "green" if n < 5 else "red" if n == 5 else "blue"); p.arrow(150 + 4 * 62 - 4, 206, 150 + 4 * 62 - 4, 172, "red"); p.text(150 + 4 * 62 + 6, 200, "skips four, starts at 6: order 5 is lost", "red", 14)
    p.line(20, 220, 840, 220)
    p.text(20, 258, "after = 4", "green", 15, bold=True); line(236, range(2, 10), lambda n: "green" if n < 5 else "blue"); p.arrow(150 + 3 * 62 - 4, 308, 150 + 3 * 62 - 4, 274, "green"); p.text(150 + 3 * 62 + 6, 302, "starts at 5, whatever happened before", "green", 14)
    return p


def de06(m):
    p = Pic(860, 330, "Balance isn't the goal; less work is")
    p.text(20, 28, "Left join, 70% of rows without a key", "grey", 14, bold=True)
    s = 420 / float(m("DE-06:1_left_join_null_keys:shuffle_write"))
    for y, k, t, h in ((42, "1_left_join_null_keys", "everything is shuffled", "red"), (88, "2_null_keys_set_aside", "NULL keys set aside", "green")):
        w = float(m(f"DE-06:{k}:shuffle_write")); p.box(20, y, round(w * s), 36, f"{w:.0f} MB", h); p.text(30 + round(w * s), y + 23, f"{t}: {m(f'DE-06:{k}:median')} s", h, 14, bold=True)
    p.line(20, 146, 840, 146)
    p.text(20, 174, "Running sum, 70% of rows in one account", "grey", 14, bold=True)
    p.box(20, 188, 420, 36, f"one window: {m('DE-06:3_window_hot_account:rec_max')} rows in one task", "orange"); p.text(450, 211, f"{m('DE-06:3_window_hot_account:median')} s, {m('DE-06:3_window_hot_account:task_s')} s of work", "orange", 14, bold=True)
    for i in range(3): p.box(20 + i * 142, 236, 136, 36, "one day" if i else "daily totals", "blue", size=12)
    p.text(450, 259, f"two levels: {m('DE-06:4_window_in_two_levels:median')} s, {m('DE-06:4_window_in_two_levels:task_s')} s of work", "blue", 14, bold=True)
    p.text(20, 308, "Smaller tasks, more work. On four cores, the simple window won.", "grey", 14, bold=True)
    return p


def de11(m):
    a = {r[1]: r for r in recorded("DE-11", "cow") if r[0] == "Delta"}["delete one row"]; b = {r[1]: r for r in recorded("DE-11", "mor") if r[0] == "Delta"}["delete one row"]
    p = Pic(860, 330, "Deleting one row: rewrite the file, or write a note about it")
    p.text(20, 28, "Copy-on-write", "orange", 15, bold=True)
    p.box(20, 42, 170, 70, "old file\n1,000,000 rows", "grey", dashed=True); p.arrow(190, 77, 276, 77, "orange", "rewrite"); p.box(280, 42, 170, 70, "new file\n999,999 rows", "orange"); p.text(480, 72, f"{a[3]} MB written", "orange", 18, bold=True); p.text(480, 98, "readers do nothing extra", "green", 14)
    p.line(20, 134, 840, 134)
    p.text(20, 162, "Merge-on-read", "green", 15, bold=True)
    p.box(20, 176, 170, 70, "same file\n1,000,000 rows", "blue"); p.box(280, 176, 170, 70, "deletion vector\nrow 500,000", "green"); p.arrow(280, 211, 194, 211, "green", "hides"); p.text(480, 206, f"{b[5]} KB written", "green", 18, bold=True); p.text(480, 232, "every reader applies it, until compaction", "orange", 14)
    p.line(20, 268, 840, 268)
    p.text(20, 298, "Either way the row stays in the old file until the retention has passed and cleanup has run.", "red", 14, bold=True)
    return p


def de26(m):
    o = {r[0]: r for r in recorded("DE-26", "order")}; plain, soft = o["delete from … where id = 1"][4], o["a row with status deleted, ts = 30"][4]
    p = Pic(860, 330, "A plain delete has no event time, so a late event can undo it")
    p.text(20, 28, "Merge-on-read, ordering field ts", "grey", 14, bold=True)
    for y, (mid, h, end, e) in ((44, ("delete, no ts", "orange", f"shows: {plain}", "red")), (130, ("row: deleted, ts 30", "green", f"shows: {soft}", "green"))):
        p.box(20, y, 160, 52, "paid, ts 20\nin the base file", "grey"); p.arrow(180, y + 26, 216, y + 26, "blue"); p.box(220, y, 180, 52, mid, h)
        p.arrow(400, y + 26, 436, y + 26, "blue"); p.box(440, y, 160, 52, "placed, ts 10\narrives late", "blue"); p.arrow(600, y + 26, 636, y + 26, e); p.box(640, y, 200, 52, end, e)
    p.line(20, 208, 840, 208)
    p.text(20, 236, "Four defaults to check", "grey", 14, bold=True)
    for i, (t, h) in enumerate((("insert\nignores the key", "red"), ("key is unique\nper partition", "orange"), ("no ordering field:\nlast arrival wins", "orange"), ("one writer: the second\nrolls back the first", "red"))): p.box(20 + i * 206, 252, 200, 54, t, h)
    return p


def de12(m):
    d = recorded("DE-12", "layouts")
    p = Pic(860, 330, "Compaction makes fewer files; only clustering makes narrow ones")
    for x, t in ((20, "Layout"), (300, "Files read for one customer"), (580, "Files read for one product")): p.text(x, 28, t, "grey", 14, bold=True)
    for i, r in enumerate(d):
        y = 44 + i * 50; p.text(20, y + 22, r[0], "grey", 14)
        for x, n in ((300, r[3]), (580, r[4])):
            share = n / r[1]; p.box(x, y, 200, 32, "", "grey", dashed=True); p.box(x, y, max(8, round(200 * share)), 32, "", "red" if share > .5 else "green"); p.text(x + 208, y + 21, f"{n}/{r[1]}", "red" if share > .5 else "green", 13, bold=True)
    p.text(20, 316, "Sorting serves one column. A curve over both gives each file a small range of each.", "green", 14, bold=True)
    return p


def de15(m):
    g = recorded("DE-15", "grow")[0]
    p = Pic(860, 340, "The key picks the partition; the partition is the only order there is")
    p.box(20, 60, 110, 60, "producer\nkey: order id")
    for i in range(4):
        y = 34 + i * 40; p.arrow(130, 90, 216, y + 15, "blue"); p.box(220, y, 240, 30, f"partition {i}: 0 1 2 3 …", "blue", size=12)
    for i in range(6):
        y = 24 + i * 32; p.box(580, y, 180, 26, f"consumer {i + 1}" + ("" if i < 4 else ": idle"), "green" if i < 4 else "grey", dashed=i > 3, size=12)
        if i < 4: p.arrow(460, 49 + i * 40, 576, y + 13, "green")
    p.line(20, 226, 840, 226)
    p.box(20, 242, 260, 46, "commit, then work\ncrash: message lost", "red"); p.box(300, 242, 260, 46, "work, then commit\ncrash: message repeated", "orange"); p.box(580, 242, 260, 46, "work with a key, then commit\nrepeat changes nothing", "green")
    p.text(20, 322, f"From {g[1]} to {g[2]} partitions, {g[3]} of {g[0]:,} keys moved: their order is broken.", "red", 14, bold=True)
    return p


def de17(m):
    d = recorded("DE-17", "crash")
    p = Pic(860, 340, "The same crash: correct only where result and progress commit together, or repeats do nothing")
    data = (("Kafka to Kafka", "output + offset\none transaction", "blue"), ("Database, plain insert", "row", "red"), ("Database, upsert on id", "row with its id", "green"), ("Database, offset inside", "row + offset\none transaction", "blue"))
    p.text(20, 28, "Pipeline", "grey", 14, bold=True); p.text(250, 28, "First commit", "grey", 14, bold=True); p.text(500, 28, "Second commit", "grey", 14, bold=True); p.text(840, 28, "Total, 100 sent", "grey", 14, "end", True)
    for i, ((t, a, h), r) in enumerate(zip(data, d)):
        y = 44 + i * 62; p.text(20, y + 28, t, "grey", 14, bold=True); p.box(250, y, 180, 46, a, h)
        if i in (1, 2): p.arrow(430, y + 23, 496, y + 23, "red", "crash"); p.box(500, y, 180, 46, "offset in Kafka", "grey", dashed=True)
        p.text(840, y + 32, str(r[2]), "green" if r[2] == 100 else "red", 22, "end", True)
    p.text(20, 322, "Two commits always leave a gap. The upsert makes the repeat harmless.", "green", 14, bold=True)
    return p


def bars(p, x, y, data, scale, step=44, size=14, h=32):
    """Horizontal bars: (value, text behind the bar, hue)."""
    for i, (v, t, hue) in enumerate(data):
        w = max(4, round(v * scale)); p.box(x, y + i * step, w, h, "", hue); p.text(x + w + 10, y + i * step + h / 2 + 5, t, hue, size, bold=True)
    return p


def de01(m):
    r = recorded("DE-01", "scans"); p = Pic(860, 320, "The same three days: 90 files or 3")
    for y, row, name, hue in ((44, r[2], "where promo", "red"), (150, r[3], "where season = 'spring'", "green")):
        p.text(20, y - 12, name, hue, 15, bold=True)
        for i in range(90):
            hit = 60 <= i < 63; p.box(20 + i % 45 * 14, y + i // 45 * 30, 11, 24, "", "green" if hit else hue if hue == "red" else "grey", dashed=hue == "green" and not hit)
        p.text(670, y + 24, f"{row[1]} files read", hue, 18, bold=True); p.text(670, y + 50, f"{row[4]} s", hue, 15)
    p.text(20, 244, "Each square is one day. Only three days had the promotion.", "grey", 13)
    p.text(20, 276, "Green squares: the days that the calendar table asks for.", "grey", 13)
    p.text(20, 306, "Same result. Only the number of files read shows the difference.", "blue", 14, bold=True)
    return p


def de03(m):
    r = {x[0]: x for x in recorded("DE-03", "steps")}["join, groupBy(g), write"]
    p = Pic(860, 330, "A join and a group by: 1 job, 4 stages, 20 tasks")
    def stage(x, y, n, t, hue):
        w = 40 + min(n, 8) * 13; p.text(x, y - 8, t, hue, 13, bold=True)
        for i in range(n): p.box(x + i * 15, y, 12, 44, "", hue)
        p.text(x, y + 64, f"{n} task" + "s" * (n > 1), "grey", 12)
    stage(20, 50, 3, "read events", "blue"); stage(20, 170, 1, "read small table", "blue"); stage(310, 108, 8, "join by k", "blue"); stage(610, 108, 8, "group by g", "green")
    p.arrow(80, 76, 300, 118, "orange"); p.arrow(50, 192, 300, 144, "orange"); p.arrow(438, 130, 600, 130, "orange")
    p.text(182, 72, "shuffle", "orange", 14, bold=True); p.text(495, 118, "shuffle", "orange", 14, bold=True)
    p.line(20, 262, 840, 262)
    p.text(20, 290, f"Reported by Spark: {r[1]} job, {r[2]} stages, {r[4]} tasks. Each shuffle starts a new stage.", "grey", 14, bold=True)
    p.text(20, 316, "One task per partition. The slowest task decides when a stage ends.", "blue", 14, bold=True)
    return p


def de04(m):
    r = recorded("DE-04", "shuffles"); p = Pic(860, 330, "Same result, a fraction of the data moved")
    for i, (a, b, ta, tb) in enumerate(((0, 1, "collect_list, then sum", "sum"), (2, 3, "join, then group", "group, then join"), (4, 5, "carry all columns", "only the columns used"))):
        y = 18 + i * 92; s = 400 / r[a][1]
        for j, (k, t, hue) in enumerate(((a, ta, "red"), (b, tb, "green"))):
            w = max(4, round(r[k][1] * s)); p.box(210, y + j * 38, w, 30, "", hue); p.text(200, y + j * 38 + 20, t, hue, 13, "end"); p.text(220 + w, y + j * 38 + 20, f"{r[k][1]} MB, {r[k][3]} s", hue, 14, bold=True)
    p.text(20, 316, "MB shuffled. First ask why the data moves, then how.", "blue", 14, bold=True)
    return p


def de09(m):
    r = recorded("DE-09", "heaps"); p = Pic(860, 330, "Six times the memory, the same speed")
    p.text(20, 28, "One executor, 1 GB heap", "grey", 14, bold=True)
    p.box(20, 40, 110, 60, "reserved\n300 MB", "grey"); p.box(134, 40, 190, 60, f"shared by all tasks\n{r[0][1]} MB", "green"); p.box(328, 40, 130, 60, "own objects\n290 MB", "blue"); p.box(490, 40, 200, 60, "outside: Python,\nnetwork buffers", "orange", dashed=True)
    p.text(702, 64, "over the limit:", "red", 13); p.text(702, 84, "container is killed", "red", 13)
    p.line(20, 122, 840, 122); p.text(20, 150, "The same sort with three heap sizes", "grey", 14, bold=True)
    for i, x in enumerate(r):
        y = 164 + i * 42; p.text(60, y + 21, x[0], "grey", 15, "end", True); p.box(72, y, round(x[4] * 20), 32, f"{x[4]} s", "blue"); p.text(84 + round(x[4] * 20), y + 21, f"{x[2]} MB spilled, garbage collection {x[3]}%", "orange" if x[2] else "green", 14)
    p.text(20, 316, "Spill was a symptom here, not the bottleneck.", "blue", 14, bold=True)
    return p


def de10(m):
    r = {x[0]: x for x in recorded("DE-10", "columns")}; p = Pic(860, 330, "Sorting by customer: one column shrinks, another grows")
    s = 11
    p.text(140, 26, "rows in time order", "blue", 14, bold=True); p.text(500, 26, "rows in customer order", "orange", 14, bold=True)
    for i, c in enumerate(("customer_id", "event_time", "amount", "event_id")):
        y = 40 + i * 46; p.text(128, y + 21, c, "grey", 13, "end")
        for x, k, base in ((140, 1, "blue"), (500, 2, "orange")):
            v = r[c][k]; hue = base if k == 1 else ("green" if v < r[c][1] else "red" if v > r[c][1] else "grey"); w = max(4, round(v * s * .75)); p.box(x, y, w, 32, "", hue); p.text(x + w + 8, y + 21, f"{v} MB", hue, 14, bold=True)
    p.line(20, 232, 840, 232)
    p.text(128, 260, "whole file", "grey", 14, "end", True); p.text(140, 260, f"{r['file'][1]} MB", "blue", 16, bold=True); p.text(500, 260, f"{r['file'][2]} MB", "red", 16, bold=True)
    g = recorded("DE-10", "groups"); p.text(20, 292, f"Row groups that may hold one customer: {g[0][3]} of {g[0][2]} before, {g[1][3]} of {g[1][2]} after.", "green", 14, bold=True)
    p.text(20, 318, "Sort for the queries, not for the size.", "blue", 14, bold=True)
    return p


def de13(m):
    p = Pic(860, 330, "Fix the rule once, rebuild from raw")
    for i, (t, d, h) in enumerate((("raw", "what was sent", "grey"), ("clean", "types, one version,\nshared rules", "blue"), ("star", "business questions", "green"))):
        x = 20 + i * 210; p.box(x, 40, 160, 84, f"{t}\n{d}", h)
        if i: p.arrow(x - 48, 82, x - 4, 82, h)
    p.box(650, 40, 190, 36, "sales report", "green"); p.box(650, 88, 190, 36, "marketing", "green"); p.arrow(602, 82, 646, 60, "green"); p.arrow(602, 82, 646, 104, "green")
    p.box(230, 158, 160, 40, "rejected: visible", "orange"); p.arrow(310, 126, 310, 154, "orange")
    a = recorded_sql("50_de_layers:clean_v1")[0][1]; b = recorded_sql("50_de_layers:clean_v2")[0][1]
    p.line(20, 216, 840, 216); p.text(20, 246, "Austria, refund counted as a sale:", "grey", 14); p.text(290, 246, str(a), "red", 18, bold=True); p.text(400, 246, "after the correction:", "grey", 14); p.text(560, 246, str(b), "green", 18, bold=True)
    p.text(20, 280, "With raw data: change the rule, rebuild.", "green", 14, bold=True)
    p.text(20, 308, "Without it: the type of each event is gone, and so is the repair.", "red", 14, bold=True)
    return p


def de14(m):
    p = Pic(860, 340, "The bookmark passes an order that isn't visible yet")
    p.text(20, 44, "order 1", "grey", 14, bold=True); p.box(110, 24, 400, 32, "open transaction", "orange", dashed=True); p.arrow(510, 40, 560, 40, "orange"); p.text(568, 45, "commit: visible", "orange", 14, bold=True)
    p.text(20, 98, "order 2", "grey", 14, bold=True); p.box(230, 78, 110, 32, "commit", "blue"); p.text(568, 99, "deleted later", "grey", 14)
    p.line(400, 14, 400, 150); p.text(408, 142, "poll: finds order 2, bookmark moves on", "red", 14, bold=True)
    p.line(20, 166, 840, 166)
    r = {x[0]: x[1] for x in recorded("DE-14", "result")}
    for i, (k, h) in enumerate((("source", "grey"), ("copy made by polling", "red"), ("copy made from the log", "green"))):
        p.text(20, 197 + i * 40, k, h, 14, bold=True); p.box(230, 176 + i * 40, 280, 32, r[k], h)
    w = recorded("DE-14", "wal"); p.text(540, 197, "But if the reader stops:", "orange", 14, bold=True); p.text(540, 224, f"the source's log grows, {w[0][1]} to {w[1][1]} MB", "orange", 14); p.text(540, 251, "until its disk is full", "orange", 14)
    p.text(20, 324, "The log knows deletes and the order of commits. A timestamp column doesn't.", "blue", 14, bold=True)
    return p


def de18(m):
    r = recorded("DE-18", "styles"); p = Pic(860, 320, "Every run is green. One table is right.")
    for i, t in enumerate(("1 March", "2 March", "3 March")): p.text(385 + i * 120, 28, t, "grey", 14, "middle", True)
    for i, x in enumerate(r):
        y = 40 + i * 54; p.text(20, y + 26, x[0], "grey", 14, bold=not i)
        for j in range(3): ok = x[j + 1] == r[0][j + 1]; p.box(335 + j * 120, y, 100, 40, str(x[j + 1]), "blue" if not i else "green" if ok else "red", size=16)
        if i: p.text(710, y + 26, "all runs green", "green", 14)
    p.line(20, 262, 840, 262)
    p.text(20, 288, "1 March: the worker was lost after writing, then retried. 2 March: run again by hand.", "grey", 14)
    p.text(20, 312, "Take the day from the run, and replace that day.", "blue", 14, bold=True)
    return p


def de19(m):
    p = Pic(860, 330, "Write, audit, publish: readers never see the bad batch")
    p.box(20, 60, 130, 70, "new batch", "grey"); p.arrow(150, 95, 206, 95, "blue", "write"); p.box(210, 60, 160, 70, "new version\nnobody reads it", "orange", dashed=True); p.arrow(370, 95, 426, 95, "blue", "audit"); p.box(430, 60, 150, 70, "rows, set,\nagainst usual", "blue")
    p.arrow(580, 80, 656, 60, "green"); p.box(660, 36, 180, 46, "publish: move pointer", "green"); p.arrow(580, 110, 656, 134, "red"); p.box(660, 112, 180, 46, "stop: old data stays", "red")
    p.arrow(505, 130, 505, 168, "orange"); p.box(430, 172, 150, 40, "bad rows, reason", "orange")
    p.line(20, 230, 840, 230)
    r = recorded("DE-19", "batches"); caught = [x for x in r if x[2] != "published"]
    p.text(20, 258, f"{len(caught)} bad batches of {len(r)}. A test for an empty key found none of them.", "red", 14, bold=True)
    p.text(20, 286, "In three of them, no single value was wrong: half the files, sent twice, cents.", "grey", 14)
    p.text(20, 314, "Rows, the whole set, and a comparison with the usual.", "blue", 14, bold=True)
    return p


def de20(m):
    r = recorded("DE-20", "alarms"); inc = recorded("DE-20", "incidents"); p = Pic(860, 330, "Compare Tuesday with Tuesdays")
    for j, t in enumerate(("fixed limit", "3 deviations", "same weekday")): p.text(460 + j * 140, 28, t, "grey", 14, "middle", True)
    for i, x in enumerate(inc):
        y = 40 + i * 40; p.text(20, y + 21, x[0], "grey", 14)
        for j in range(3): ok = x[2 + j] == "found"; p.box(400 + j * 140, y, 120, 32, x[2 + j], "green" if ok else "red")
    p.line(20, 246, 840, 246); p.text(20, 274, "false alarms in 12 weeks", "grey", 14)
    for j in range(3): p.text(460 + j * 140, 274, str(r[j][3]), "red" if r[j][3] else "green", 18, "middle", True)
    p.text(20, 312, "Weekdays and weekends don't belong in one average.", "blue", 14, bold=True)
    return p


def de21(m):
    r = recorded("DE-21", "idle"); p = Pic(860, 320, "Billed hours and hours of work, one day"); s = 20
    for i, (t, h) in enumerate((("stops after 10 minutes", "red"), ("stops after 1 minute", "orange"), ("and dashboard every 30 min", "blue"), ("and dashboard after the load", "green"))):
        y = 24 + i * 54; p.text(230, y + 24, t, "grey", 14, "end"); w = round(r[i][1] * s); p.box(242, y, w, 38, "", h); p.box(242, y, round(r[i][3] * s), 38, "work", "grey", size=12); p.text(250 + w, y + 25, f"{r[i][1]} h", h, 17, bold=True)
    p.line(20, 246, 840, 246)
    p.text(20, 274, "The dashboard asks every 5 minutes, so with a limit of 10 the warehouse never stops.", "grey", 14)
    p.text(20, 302, "Until it stops, faster queries save nothing.", "blue", 14, bold=True)
    return p


def de22(m):
    c = recorded("DE-22", "crack"); g = recorded("DE-22", "groups"); p = Pic(860, 330, "A hash with few possible inputs can be reversed")
    p.box(20, 30, 170, 50, "phone number", "blue"); p.arrow(190, 55, 256, 55, "blue", "SHA-256"); p.box(260, 30, 170, 50, "9f2c…", "grey"); p.arrow(430, 68, 500, 68, "red"); p.arrow(500, 42, 434, 42, "red"); p.box(504, 30, 190, 50, "try every number", "red"); p.text(708, 52, "recovered:", "red", 14); p.text(708, 74, c[0][1], "red", 16, bold=True)
    p.box(20, 100, 170, 50, "person", "blue"); p.arrow(190, 125, 256, 125, "green"); p.box(260, 100, 170, 50, "random token", "green"); p.box(504, 100, 190, 50, "link table, protected", "green", dashed=True); p.arrow(500, 125, 434, 125, "green"); p.text(708, 122, "erase one row,", "green", 14); p.text(708, 142, "events stay", "green", 14)
    p.line(20, 170, 840, 170); p.text(20, 198, "People who are alone in their group, without any name", "grey", 14, bold=True)
    for i, x in enumerate(g): y = 210 + i * 32; p.text(330, y + 18, x[0], "grey", 13, "end"); w = max(4, round(x[1] * 3.6)); p.box(342, y, w, 25, "", "red" if x[1] else "green"); p.text(352 + w, y + 18, f"{x[1]:.0f}%", "red" if x[1] else "green", 15, bold=True)
    p.text(20, 322, "Removing the name isn't enough.", "blue", 14, bold=True)
    return p


def de23(m):
    p = Pic(860, 330, "The filter decides whether the right documents are found")
    p.text(20, 28, "Right documents found, if a customer may see 1% of all", "grey", 14, bold=True)
    for i, (x, h) in enumerate(zip(recorded("DE-23", "filter"), ("red", "red", "orange", "green"))):
        y = 40 + i * 38; w = max(4, round(x[2] * 4)); p.text(228, y + 20, x[0], "grey", 13, "end"); p.box(240, y, w, 30, "", h); p.text(250 + w, y + 21, f"{x[2]}%", h, 15, bold=True)
    p.line(20, 202, 840, 202); p.text(20, 230, "Documents moved to a new embedding model", "grey", 14, bold=True)
    for i, x in enumerate(recorded("DE-23", "model")): p.box(20 + i * 276, 242, 262, 50, f"{x[0]} moved\nold model finds {x[1]}%, new {x[2]}%", "red" if i == 1 else "green")
    p.text(20, 320, "The index reports no error in any of these cases. Only a test set shows it.", "blue", 14, bold=True)
    return p


def de24(m):
    w = recorded("DE-24", "wait"); b = recorded("DE-24", "backlog"); p = Pic(860, 330, "The last few percent are the expensive ones")
    p.text(110, 28, "99% wait less than", "blue", 14, bold=True); p.text(480, 28, "catching up after 2 hours down", "orange", 14, bold=True)
    for i, (x, y0) in enumerate(zip(w, b)):
        y = 42 + i * 52; h = ("green", "green", "orange", "red")[i]; p.text(20, y + 25, f"{x[0]} busy", "grey", 14, bold=True)
        a = max(4, round(x[2] * 13)); p.box(110, y, a, 38, "", h); p.text(118 + a, y + 25, f"{x[2]} s", h, 15, bold=True)
        c = max(4, round(y0[1] * 7)); p.box(480, y, c, 38, "", h); p.text(488 + c, y + 25, f"{y0[1]:.0f} h", h, 15, bold=True)
    p.line(20, 260, 840, 260)
    p.text(20, 288, "Four servers, one second of work per event on average, random arrivals.", "grey", 14)
    p.text(20, 316, "Spare capacity isn't waste. It's what works off the queue.", "blue", 14, bold=True)
    return p


def de25(m):
    s = {x[0]: x[1] for x in recorded("DE-25", "size")}; p = Pic(860, 340, "One stream of events, two promises: soon, and correct")
    p.box(20, 110, 120, 56, "scanners,\nvans, depots", "grey"); p.arrow(140, 138, 186, 138); p.box(190, 110, 130, 56, "Kafka\nkey = parcel", "blue")
    p.arrow(320, 126, 376, 70, "blue"); p.box(380, 40, 130, 56, "stream job", "blue"); p.arrow(510, 60, 556, 46, "blue"); p.arrow(510, 78, 556, 106, "blue"); p.box(560, 20, 280, 46, "latest state → customer page, 1 minute", "blue", size=12); p.box(560, 82, 280, 46, "delays per depot → operations, minutes", "blue", size=12)
    p.arrow(320, 150, 376, 204, "green"); p.box(380, 178, 130, 56, "raw table\nunchanged", "green"); p.arrow(510, 206, 556, 206, "green"); p.box(560, 178, 280, 56, "clean → star → bill\nnext day, reconciled", "green")
    p.line(20, 256, 840, 256)
    p.text(20, 284, f"{s['events per second, average']:,} events per second, {s['events per second, peak']:,} at peak, {s['MB per second, peak']} MB per second: nothing exotic.", "grey", 14)
    p.text(20, 314, "Finance needs it correct, customers need it soon. Don't force both into one path.", "blue", 14, bold=True)
    return p


# ---- batch 7: the remaining SQL and Python decks

def sql01(m):
    p = Pic(860, 330, "Read less first, then move less")
    p.text(250, 28, "megabytes moved", "grey", 13, bold=True); p.text(560, 28, "seconds", "grey", 13, bold=True)
    for i, x in enumerate(recorded("SQL-01", "steps")):
        y = 40 + i * 44; h = ("red", "orange", "orange", "green", "green")[i]; p.text(238, y + 22, x[0], "grey", 14, "end")
        a = max(4, round(x[2] * .6)); p.box(250, y, a, 32, "", h); p.text(258 + a, y + 22, f"{x[2]:g}", h, 14, bold=True)
        b = max(4, round(x[4] * 22)); p.box(560, y, b, 32, "", h); p.text(568 + b, y + 22, f"{x[4]:.1f}", h, 14, bold=True)
    p.line(20, 268, 840, 268); p.text(20, 298, "Does it read too much? Move too much? Do work twice? Is it uneven? In this order.", "blue", 14, bold=True)
    return p


def sql06(m):
    p = Pic(860, 330, "A customer without a match still has one row")
    p.text(20, 28, "Orders paid: 2 by Ada, none by Ben and Cy", "grey", 14, bold=True)
    rows(p, 20, 42, (110, 130, 170, 150, 200), (("customer", "correct", "inner join", "left join, count(*)", "count first, then left join"), ("Ada", "2", "2", "2", "2"), ("Ben", "0", "missing", "1", "0"), ("Cy", "0", "missing", "1", "0")), {}, h=32)
    for i in (1, 2):
        y = 42 + (i + 1) * 32; p.box(260, y, 170, 32, "missing", "red"); p.box(430, y, 150, 32, "1", "red"); p.box(580, y, 200, 32, "0", "green")
    p.line(20, 192, 840, 192); p.text(20, 220, "Time in PostgreSQL", "grey", 14, bold=True)
    for i, (x, h) in enumerate(zip(recorded("SQL-06", "correlated"), ("red", "green", "green"))):
        y = 232 + i * 31; w = max(5, round(x[1] * .32)); p.text(310, y + 18, x[0], "grey", 13, "end"); p.box(322, y, w, 25, "", h); p.text(330 + w, y + 18, f"{x[1]} ms", h, 14, bold=True)
    return p


def sql07(m):
    r = recorded_sql("61_sql_rollup:rollup"); p = Pic(860, 340, "Sums add up. People and percentages don't")
    data = [("country", "city", "amount", "customers", "margin")] + [(a, b, c, d, f"{e}%") for a, b, c, d, e in r]
    rows(p, 20, 20, (130, 120, 90, 100, 90), data, {3: "orange", 4: "green", 6: "green", 7: "green"}, h=32)
    p.text(580, 132, "a real missing value:", "orange", 14, bold=True); p.text(580, 152, "grouping(city) = 0", "orange", 14)
    p.text(580, 188, "totals: grouping(city) = 1", "green", 14, bold=True)
    p.text(580, 226, "180 + 120 = 300", "green", 15, bold=True); p.text(580, 250, "2 + 2 isn't 3: one buys in both", "red", 14, bold=True)
    p.text(20, 316, "A stored rollup without a level column will be summed by someone, and give three times the revenue.", "blue", 14, bold=True)
    return p


def sql12(m):
    p = Pic(860, 320, "The window needs the row that the filter threw away")
    for i, (d, v, old) in enumerate((("30 Jan", "10", 1), ("2 Feb", "12", 0), ("5 Feb", "11", 0))):
        p.box(20 + i * 150, 44, 120, 46, f"{d}\nprice {v}", "grey" if old else "blue", dashed=bool(old))
        if i: p.arrow(20 + i * 150 - 30, 67, 20 + i * 150 - 4, 67, "green")
    p.text(20, 30, "price of the pen", "grey", 14, bold=True); p.line(155, 36, 155, 100)
    p.text(480, 62, "The report starts on 1 February,", "grey", 14); p.text(480, 82, "but 2 Feb is compared with 30 Jan.", "grey", 14)
    for i, (t, a, h) in enumerate((("filter first, then window", "2 Feb: change is NULL", "red"), ("window over everything, then filter", "2 Feb: +2, but reads all years", "orange"), ("31 days more inside, exact filter outside", "2 Feb: +2, reads two months", "green"))):
        y = 122 + i * 48; p.box(20, y, 330, 38, t, h); p.arrow(350, y + 19, 396, y + 19, h); p.text(406, y + 24, a, h, 15, bold=True)
    p.line(20, 274, 840, 274); p.text(20, 302, "May the filter pass? Only if the remaining rows get the same value without the removed ones.", "blue", 14, bold=True)
    return p


def sql13(m):
    p = Pic(860, 330, "3,000 folders for 28 MB")
    p.text(170, 28, "files", "grey", 13, bold=True); p.text(290, 28, "one day, ms", "grey", 13, bold=True); p.text(580, 28, "one customer, ms", "grey", 13, bold=True)
    for i, x in enumerate(recorded("SQL-13", "layouts")):
        y = 40 + i * 42; h = ("green", "green", "orange", "red")[i]; p.text(150, y + 21, x[0], "grey", 14, "end"); p.text(170, y + 21, f"{x[1]:,}", h, 15, bold=True)
        for x0, v in ((290, x[3]), (580, x[4])): w = max(4, round(v * .55)); p.box(x0, y, w, 30, "", h); p.text(x0 + w + 8, y + 21, str(v), h, 14, bold=True)
    p.line(20, 216, 840, 216); p.text(20, 242, "Folders by load date, question about the event date", "grey", 14, bold=True)
    for i, (x, h) in enumerate(zip(recorded("SQL-13", "late"), ("orange", "red", "green"))):
        p.box(20 + i * 276, 254, 262, 54, f"{x[0]}\n{x[1]:,} events" + (", reads everything" if i == 0 else ", late ones missing" if i == 1 else ""), h, size=12)
    return p


def sql14(m):
    r = recorded("SQL-14", "ranges"); p = Pic(860, 340, "Without an equals sign, every row meets every row")
    p.text(20, 28, "ip between low and high", "red", 14, bold=True); p.text(470, 28, "the same, and bucket = bucket", "green", 14, bold=True)
    for i in range(4):
        p.box(20, 44 + i * 34, 90, 26, "visit", "blue"); p.box(300, 44 + i * 34, 90, 26, "range", "grey"); p.box(470, 44 + i * 34, 90, 26, "visit", "blue"); p.box(750, 44 + i * 34, 90, 26, "range", "grey"); p.arrow(560, 57 + i * 34, 746, 57 + i * 34, "green")
        for j in range(4): p.line(110, 57 + i * 34, 300, 57 + j * 34, "red", False)
    p.text(20, 202, f"8 billion comparisons, {r[0][2]:g} task seconds", "red", 15, bold=True); p.text(470, 202, f"{r[1][2]:g} task seconds", "green", 15, bold=True)
    p.line(20, 220, 840, 220); p.text(20, 246, "Sent over the network, for a join with 1,000 GB", "grey", 14, bold=True)
    mv = recorded("SQL-14", "moved")
    for i, x in enumerate(mv[1:3]):
        p.box(20 + i * 420, 258, 400, 60, f"10 GB copied to {x[1]} machines: {x[2]:,} GB\nboth sides redistributed: {x[3]:,} GB", "green" if x[2] < x[3] else "red", size=14)
    return p


def sql15(m):
    p = Pic(860, 330, "The planner multiplies, as if city and country were strangers")
    e = recorded("SQL-15", "estimates")[2]
    p.box(20, 40, 170, 50, "city = 'city 7'\n1 of 1,000 rows", "blue"); p.text(200, 70, "×", "grey", 18, bold=True); p.box(222, 40, 190, 50, "country = 'country 7'\n1 of 50 rows", "blue"); p.text(424, 70, "×  1,000,000 rows  =", "grey", 14, bold=True); p.box(600, 40, 110, 50, "20 rows", "red", size=16); p.text(724, 70, f"came: {e[1]:,}", "red", 15, bold=True)
    p.text(20, 130, "But every row of city 7 is in country 7. After CREATE STATISTICS (dependencies):", "grey", 14); p.box(600, 108, 110, 36, f"{e[3]} rows", "green", size=15)
    p.line(20, 164, 840, 164); p.text(20, 192, "What an estimate of 1 row does to a join with 1,000,000", "grey", 14, bold=True)
    for i, (x, h) in enumerate(zip(recorded("SQL-15", "join"), ("red", "green"))):
        y = 206 + i * 40; w = round(x[3] * 300); p.text(120, y + 20, x[0], "grey", 14, "end"); p.box(132, y, w, 30, "", h); p.text(142 + w, y + 20, f"{x[3]} s" + (", chosen" if i == 0 else ""), h, 15, bold=True)
    p.text(20, 316, "Find the first step, from the scans upwards, where expected and actual rows differ ten times.", "blue", 14, bold=True)
    return p


def sql17(m):
    p = Pic(860, 330, "Every change has a sign")
    p.text(20, 28, "What happened", "grey", 14, bold=True); p.text(340, 28, "As changes", "grey", 14, bold=True); p.text(620, 28, "Stored total", "grey", 14, bold=True)
    for i, (a, b, c) in enumerate((("new: cap, 40", "+1  cap 40", "cap: 1 row, 40"), ("corrected: pen, 30 becomes 25", "−1  pen 30     +1  pen 25", "pen: 2 rows, 40 becomes 35"), ("deleted: ink, 20", "−1  ink 20", "ink: 0 rows, so delete it"))):
        y = 42 + i * 48; p.box(20, y, 260, 38, a, "grey"); p.arrow(280, y + 19, 336, y + 19); p.box(340, y, 220, 38, b, "blue"); p.arrow(560, y + 19, 616, y + 19, "green"); p.box(620, y, 220, 38, c, "green")
    p.line(20, 196, 840, 196)
    p.text(20, 224, "Only new rows added, without the minus:", "red", 14, bold=True); p.text(320, 224, "pen 65 instead of 35, and ink still sells 20", "red", 14)
    for i, (t, d, h) in enumerate((("sum, count, avg", "exact from the changes", "green"), ("max, min", "recalculate for that group", "orange"), ("distinct count", "keep a counter per value", "orange"))): p.box(20 + i * 276, 244, 262, 48, f"{t}\n{d}", h)
    p.text(20, 320, "Each change exactly once: store its position in the same transaction.", "blue", 14, bold=True)
    return p


def sql20(m):
    p = Pic(860, 340, "Multiply along a path, add over the paths")
    p.box(330, 20, 120, 40, "1 bike", "blue"); p.arrow(350, 60, 210, 106, "blue"); p.arrow(430, 60, 570, 106, "blue"); p.text(236, 82, "× 2", "blue", 15, "end", bold=True); p.text(530, 82, "× 1", "blue", 15, bold=True)
    p.box(140, 110, 120, 40, "2 wheels", "blue"); p.box(520, 110, 120, 40, "1 frame", "blue")
    for x1, x2, t, lab, h in ((170, 90, "60 spokes", "× 30", "blue"), (230, 290, "8 screws", "× 4", "orange"), (550, 490, "6 screws", "× 6", "orange"), (610, 690, "3 tubes", "× 3", "blue")):
        p.arrow(x1, 150, x2, 196, h); p.box(x2 - 60, 200, 120, 40, t, h); p.text((x1 + x2) / 2 + (-14 if x2 < x1 else 14), 172, lab, h, 14, "end" if x2 < x1 else "start", bold=True)
    p.text(390, 226, "+", "orange", 20, "middle", bold=True); p.text(390, 268, "14 screws", "orange", 17, "middle", bold=True)
    p.line(20, 284, 840, 284); p.text(20, 312, "Use UNION ALL. With UNION, two paths that give the same part and quantity become one, and screws are missing.", "blue", 14, bold=True)
    return p


def sql21(m):
    p = Pic(860, 330, "Two lists in one row: unfold them one at a time")
    p.box(20, 40, 160, 90, "order 1\nitems: A, B\ncoupons: X, Y\nrevenue 25", "blue")
    p.arrow(180, 66, 256, 66, "red", "both"); p.box(260, 30, 270, 70, "A·X   A·Y   B·X   B·Y\n4 rows, revenue 50", "red"); p.text(546, 60, "and every order with one", "red", 14, bold=True); p.text(546, 80, "empty list is gone", "red", 14, bold=True)
    p.arrow(180, 112, 256, 134, "green"); p.box(260, 112, 270, 48, "items → sum per order\nrevenue 25", "green"); p.text(546, 142, "then coupons, separately", "green", 14, bold=True)
    p.line(20, 178, 840, 178); p.text(20, 206, "Three kinds of nothing", "grey", 14, bold=True)
    for i, (a, b) in enumerate((("[ ]", "known: there are none"), ("null", "known field, no value"), ("field is missing", "perhaps an older sender"))): p.box(20 + i * 184, 218, 174, 48, f"{a}\n{b}", "grey", size=12)
    b = recorded_sql("65_sql_json:big_ids")[0]; p.text(590, 206, "An id that went through a float", "grey", 14, bold=True); p.box(590, 218, 250, 48, f"{b[0]} becomes\n{b[1]}", "red")
    p.text(20, 306, "Parse JSON once, in the clean layer, into typed columns and one table per list.", "blue", 14, bold=True)
    return p


def sql22(m):
    p = Pic(860, 330, "One of them isn't all of them")
    p.text(20, 28, "Required: sql and python", "grey", 14, bold=True)
    rows(p, 20, 42, (90, 220, 130, 150, 170), (("person", "has done", "IN (…)", "count rows", "count distinct courses"), ("Ada", "sql, python, spark", "yes", "2, yes", "2, yes"), ("Ben", "sql, sql", "yes", "2, yes", "1, no"), ("Cy", "sql, python", "yes", "2, yes", "2, yes")), {}, h=34)
    p.box(330, 110, 130, 34, "yes", "red"); p.box(460, 110, 150, 34, "2, yes", "red"); p.box(610, 110, 170, 34, "1, no", "green")
    p.line(20, 200, 840, 200); p.text(20, 228, "Are both tables equal?", "grey", 14, bold=True)
    p.box(20, 242, 170, 44, "a: 1, 2, 2, 3", "blue"); p.box(204, 242, 170, 44, "b: 1, 2, 3, 3", "blue")
    p.box(420, 214, 200, 40, "EXCEPT: 0 differences", "red"); p.box(420, 262, 200, 40, "EXCEPT ALL: 2 differences", "green"); p.text(634, 239, "duplicates removed first", "red", 13); p.text(634, 287, "every row counts", "green", 13)
    p.text(20, 322, "Same number of rows, too. A count wouldn't have found it.", "blue", 14, bold=True)
    return p


def sql23(m):
    a = {x[0]: x for x in recorded("SQL-23", "answers")}; p = Pic(860, 330, "Four engines, no error, different answers")
    keys = (("7 / 2", "7 / 2"), ("cast(2.5 as integer)", "cast(2.5 as integer)"), ("cast('12x' as integer)", "cast('12x' as integer)"), ("0.1 + 0.2 = 0.3", "0.1 + 0.2 = 0.3"), ("order by x: first row of 1, NULL", "order by x: first of 1, NULL"), ("round(2.5)", "round(2.5)"))
    data = [("", "PostgreSQL", "DuckDB", "Spark", "SQLite")] + [(t, *a[k][1:5]) for k, t in keys]
    rows(p, 20, 20, (240, 140, 140, 140, 140), data, {}, h=34)
    for i, (k, _) in enumerate(keys):
        v = a[k][1:5]; y = 54 + i * 34; p.box(20, y, 240, 34, keys[i][1], "grey")
        for j, x in enumerate(v): p.box(260 + j * 140, y, 140, 34, x, "green" if len(set(v)) == 1 else "blue" if x == v[0] else "orange")
    p.text(20, 288, "The translated query runs. Only the comparison of results shows what changed.", "grey", 14)
    p.text(20, 314, "Write what you mean: 1.0 * a / b, nulls last, floor or round, a date as a parameter.", "blue", 14, bold=True)
    return p


def sql25(m):
    p = Pic(860, 330, "45 minutes: the plan and the four traps")
    x = 20
    for t, n, h in (("1", 10, "blue"), ("2", 10, "blue"), ("3", 12, "blue"), ("4", 8, "blue"), ("check", 5, "green")):
        w = n * 18; p.box(x, 24, w - 4, 50, f"{'question ' + t if t != 'check' else t}\n{n} min", h); x += w
    p.text(20, 108, "Question", "grey", 14, bold=True); p.text(290, 108, "Trap in the data", "red", 14, bold=True); p.text(570, 108, "What saves you", "green", 14, bold=True)
    for i, (a, b, c) in enumerate((("1  rides and money per month", "two payments, one ride: fare counts twice", "one row per ride first"), ("2  first and second ride", "riders without a ride, cancelled rides", "number, then pivot"), ("3  share of active riders", "inactive riders aren't in the rides", "frame: month × rider"), ("4  fare against payment", "a cancelled ride should cost 0", "start with all rides"))):
        y = 120 + i * 40; p.box(20, y, 250, 32, a, "grey"); p.box(286, y, 270, 32, b, "red", size=12); p.box(572, y, 260, 32, c, "green")
    p.text(20, 314, "Before you write: \"one row per …\". It's the most useful sentence in the interview.", "blue", 14, bold=True)
    return p


def py02(m):
    p = Pic(860, 330, "A new dict with the old list inside")
    p.box(20, 40, 150, 56, "DEFAULTS\ncolumns", "grey"); p.box(20, 120, 150, 56, "cfg = dict(…)\ncolumns", "blue"); p.arrow(170, 68, 246, 100, "red"); p.arrow(170, 148, 246, 116, "red"); p.box(250, 80, 170, 56, "one list\nid, amount, iban", "red"); p.text(20, 206, "append changes both", "red", 15, bold=True)
    p.box(470, 40, 150, 56, "DEFAULTS\ncolumns", "grey"); p.box(470, 120, 150, 56, "cfg, built new\ncolumns", "blue"); p.arrow(620, 68, 676, 68, "green"); p.arrow(620, 148, 676, 148, "green"); p.box(680, 40, 160, 56, "list\nid, amount", "green"); p.box(680, 120, 160, 56, "new list\nid, amount, iban", "green"); p.text(470, 206, "nothing is shared", "green", 15, bold=True)
    p.line(20, 226, 840, 226)
    for i, (a, b) in enumerate((("def f(x, errors=[])", "one list for all calls"), ("lambda in a loop", "all use the last value"), ("remove while looping", "the next one is skipped"))): p.box(20 + i * 276, 242, 262, 46, f"{a}\n{b}", "orange")
    p.text(20, 316, "A test with one call can't find shared state. It needs two.", "blue", 14, bold=True)
    return p


def py03(m):
    p = Pic(860, 320, "Twice the data, four times the wait")
    p.text(150, 28, "search a list for each order", "red", 14, bold=True); p.text(600, 28, "look up in a dict", "green", 14, bold=True)
    for i, (n, a, b) in enumerate(recorded("PY-03", "join")):
        y = 42 + i * 46; p.text(130, y + 23, f"{n:,} orders", "grey", 14, "end"); w = max(5, round(a * 1.15)); p.box(150, y, w, 34, "", "red"); p.text(158 + w, y + 23, f"{a:.0f} ms", "red", 15, bold=True)
        p.box(600, y, 5, 34, "", "green"); p.text(616, y + 23, f"{b:.1f} ms", "green", 15, bold=True)
    p.line(20, 190, 840, 190); p.text(20, 218, "The second loop hides here:", "grey", 14, bold=True)
    for i, t in enumerate(("x in some_list", "list.index(x)", "list.count(x)", "list.pop(0)", "next(… for … if …)")): p.box(20 + i * 166, 230, 154, 34, t, "orange")
    p.text(20, 300, "Test with two sizes. One timing says nothing about how it grows.", "blue", 14, bold=True)
    return p


def py05(m):
    p = Pic(860, 320, "Each step has a name and can be tested alone")
    p.box(20, 40, 190, 120, "report()\nreads, checks, converts,\ndecides, adds up,\nformats", "red"); p.text(20, 188, "if amount:  0 is \"missing\"", "red", 14, bold=True)
    for i, (t, d) in enumerate((("number(text)", "text → Decimal or None"), ("clean(row)", "one row → one row or None"), ("by_country(rows)", "many rows → few"))):
        y = 30 + i * 54; p.box(300, y, 230, 44, f"{t}\n{d}", "green")
        if i < 2: p.arrow(415, y + 44, 415, y + 53, "green", width=1)
        p.arrow(530, y + 22, 586, y + 22, "blue"); p.box(590, y, 250, 44, ("\"0\" gives 0, \"\" gives None", "a free order is kept", "sums, without any parsing")[i], "blue", dashed=True)
    p.arrow(210, 100, 296, 100, "grey", "one at a time")
    p.line(20, 214, 840, 214)
    for i, (t, h) in enumerate((("record today's output", "grey"), ("take out one function", "blue"), ("same output?", "orange"), ("correct old errors later", "green"))):
        p.box(20 + i * 208, 230, 190, 40, t, h)
        if i: p.arrow(20 + i * 208 - 18, 250, 20 + i * 208 - 2, 250, "grey")
    p.text(20, 304, "False in Python: None, 0, 0.0, \"\", [ ], { }. Write \"is not None\" when zero is allowed.", "blue", 14, bold=True)
    return p


def py07(m):
    s = recorded("PY-07", "stable"); p = Pic(860, 320, "Equal timestamps: arrival decides, and arrival changes")
    p.text(20, 28, "Two events of the same order, both at 10:00", "grey", 14, bold=True)
    for i, (a, b, c) in enumerate((("open, seq 1", "paid, seq 2", "open"), ("paid, seq 2", "open, seq 1", "paid"))):
        y = 42 + i * 50; p.text(20, y + 25, f"run {i + 1}", "grey", 14, bold=True); p.box(80, y, 130, 38, a, "blue"); p.box(222, y, 130, 38, b, "blue"); p.arrow(352, y + 19, 416, y + 19, "red"); p.box(420, y, 110, 38, c, "red"); p.arrow(530, y + 19, 656, y + 19, "green", "time, then seq"); p.box(660, y, 110, 38, "paid", "green")
    p.text(420, 162, f"{s[0][1]} different answers in 200 orders of arrival", "red", 14, bold=True); p.text(420, 184, f"{s[1][1]} with the full key", "green", 14, bold=True)
    p.line(20, 204, 840, 204)
    for i, (t, d) in enumerate((("1  is there a time?", "missing counts as oldest"), ("2  the time", "in UTC"), ("3  sequence number", "as a number, not as text"))): p.box(20 + i * 276, 220, 262, 48, f"{t}\n{d}", "green")
    p.text(20, 302, "No two different rows may be equal. Shuffle the input in the test.", "blue", 14, bold=True)
    return p


def py10(m):
    c = recorded("PY-10", "crash"); p = Pic(860, 330, "Write beside it, then rename")
    p.text(20, 28, "open(path, 'w')", "red", 15, bold=True); p.box(20, 42, 150, 44, "yesterday\n100 rows", "green"); p.arrow(170, 64, 206, 64, "red"); p.box(210, 42, 150, 44, "empty", "red"); p.arrow(360, 64, 396, 64, "red"); p.box(400, 42, 150, 44, f"today\n{c[0][1]} of 100 rows", "red"); p.text(566, 60, "crash: yesterday is lost,", "red", 14, bold=True); p.text(566, 80, "today is incomplete", "red", 14, bold=True)
    p.text(20, 122, "temporary file, fsync, os.replace", "green", 15, bold=True); p.box(20, 136, 340, 44, "yesterday, 100 rows: still there", "green"); p.box(20, 188, 340, 40, "report.tmp, in the same folder", "orange", dashed=True); p.arrow(360, 206, 446, 166, "green"); p.text(420, 212, "rename", "green", 13); p.box(450, 142, 170, 44, "today\n100 rows", "green"); p.text(636, 160, "a reader sees the", "green", 14, bold=True); p.text(636, 180, "old or the new one", "green", 14, bold=True)
    p.line(20, 246, 840, 246); p.text(20, 274, "On S3, one upload is all or nothing. For many files, write a manifest last.", "grey", 14)
    p.text(20, 304, "A cut-off .gz fails only at its end, after thousands of good lines. Check its size or checksum first.", "blue", 14, bold=True)
    return p


def py12(m):
    r = recorded("PY-12", "rows"); p = Pic(860, 330, "Hints check the code. Someone has to check the data")
    p.text(230, 28, "dataclass with hints", "red", 14, bold=True); p.text(480, 28, "Order.parse()", "green", 14, bold=True)
    for i, x in enumerate(r):
        y = 40 + i * 34; p.text(20, y + 19, x[0].replace("amount as text ", "amount "), "grey", 14); p.box(230, y, 230, 28, "accepted, amount is text", "red"); p.box(480, y, 360, 28, x[2], "green" if i == 0 else "blue", size=12)
    p.line(20, 252, 840, 252)
    p.box(20, 264, 150, 40, "API, file, queue", "grey"); p.arrow(170, 284, 216, 284); p.box(220, 264, 170, 40, "check once, here", "green"); p.arrow(390, 284, 436, 284, "green"); p.box(440, 264, 190, 40, "inside: trust it", "blue"); p.text(646, 289, "bad rows: quarantine", "orange", 14, bold=True)
    return p


def py13(m):
    p = Pic(860, 330, "The later source wins, and the log says which it was")
    for i, (a, b) in enumerate((("default", "safe values, in the code"), ("file", "in Git, reviewed"), ("environment", "test or production"), ("command line", "this run only"))):
        p.box(20 + i * 208, 24, 190, 50, f"{a}\n{b}", "blue" if i else "grey")
        if i: p.arrow(20 + i * 208 - 18, 49, 20 + i * 208 - 2, 49, "blue")
    s = recorded("PY-13", "sources"); rows(p, 20, 96, (120, 150, 120), [("setting", "value", "from")] + [tuple(x) for x in s], {2: "orange"}, h=30)
    p.text(450, 114, "bool(\"False\") is True", "red", 16, bold=True); p.text(450, 136, "Any text that isn't empty is true.", "red", 14)
    p.text(450, 172, "At the start, all errors at once:", "green", 14, bold=True)
    for i, x in enumerate(recorded("PY-13", "errors")): p.text(450, 194 + i * 20, "· " + x[0], "green", 13)
    p.line(20, 272, 840, 272); p.text(20, 302, "A secret is never in Git and never in a log. Best is none at all: the job has its own identity.", "blue", 14, bold=True)
    return p


def py14(m):
    p = Pic(860, 330, "Decisions inside, the outside world handed in")
    p.box(300, 40, 260, 110, "plan(orders, now)\nwhich are old enough?\nhow far may the mark move?", "green"); p.text(430, 172, "pure: tested in milliseconds", "green", 14, "middle", bold=True)
    p.box(30, 40, 150, 46, "Source", "blue", dashed=True); p.box(30, 104, 150, 46, "clock", "blue", dashed=True); p.box(680, 70, 150, 46, "Store", "blue", dashed=True); p.arrow(180, 63, 296, 76, "blue", "orders"); p.arrow(180, 127, 296, 116, "blue", "now"); p.arrow(560, 93, 676, 93, "blue", "rows + mark")
    p.line(20, 192, 840, 192); p.text(20, 220, "A run with small fakes instead of an API and a database", "grey", 14, bold=True)
    r = recorded("PY-14", "runs")
    for i, x in enumerate(r[:3]): p.box(20 + i * 276, 234, 262, 50, f"{x[0]}\n" + (f"{x[1]} saved, mark {x[3]}" if i != 1 else f"nothing saved, mark stays {x[3]}"), "red" if i == 1 else "green")
    p.text(20, 316, "If a test needs five patches, the decision is in the wrong place.", "blue", 14, bold=True)
    return p


def py16(m):
    v = recorded("PY-16", "versions"); f = recorded("PY-16", "profile"); p = Pic(860, 330, "Measure first: the suspect took 4%")
    p.text(20, 28, "Share of the time", "grey", 14, bold=True); a = round(f[1][1] * 7); p.box(20, 40, a, 40, f"strptime {f[1][1]}%", "red"); p.box(20 + a, 40, round((f[0][1] - f[1][1]) * 7), 40, "other parsing", "orange", size=12); p.box(20 + round(f[0][1] * 7), 40, 40, 40, f"{f[2][1]}%", "blue"); p.text(740, 65, "the loop", "blue", 14, bold=True)
    p.line(20, 100, 840, 100); p.text(230, 126, "milliseconds", "grey", 13, bold=True); p.text(680, 126, "peak memory", "grey", 13, bold=True)
    for i, (x, h) in enumerate(zip(v, ("red", "red", "green", "green"))):
        y = 136 + i * 36; w = round(x[1] * .85); p.text(218, y + 19, x[0], "grey", 13, "end"); p.box(230, y, w, 27, "", h); p.text(238 + w, y + 19, str(x[1]), h, 14, bold=True); p.text(680, y + 19, f"{x[2]:g} MB", "green" if x[2] < 1 else "grey", 14, bold=True)
    p.text(20, 312, "Calculating or waiting? Then profile, change one thing, compare time and result.", "blue", 14, bold=True)
    return p


def py19(m):
    p = Pic(860, 330, "Same data, same question, other answer")
    v = recorded("PY-19", "values"); lab = ("id beside a missing id", "sum of all groups", "join, both keys missing", "sum of nothing")
    rows(p, 20, 20, (200, 170, 170, 170), [("", "pandas", "Polars", "Arrow")] + [(t, *x[1:4]) for t, x in zip(lab, v)], {}, h=32)
    for i in range(3): p.box(220, 52 + i * 32, 170, 32, v[i][1], "red")
    p.line(20, 196, 840, 196); p.text(20, 222, "Ten million rows: one country, then the sum per customer, in seconds", "grey", 14, bold=True)
    for i, (x, h) in enumerate(zip(recorded("PY-19", "speed"), ("blue", "red", "green", "blue"))):
        y = 232 + i * 23; w = max(5, round(x[1] * 190)); p.text(180, y + 15, x[0], "grey", 13, "end"); p.box(192, y, w, 19, "", h); p.text(200 + w, y + 15, f"{x[1]:g}", h, 13, bold=True)
    return p


def py22(m):
    p = Pic(860, 340, "Fewer round trips, fewer commits")
    p.text(290, 28, "rows per second", "grey", 13, bold=True)
    for i, (x, h) in enumerate(zip(recorded("PY-22", "speed"), ("red", "orange", "blue", "blue", "green"))):
        y = 38 + i * 32; w = max(4, round(x[1] / 2000)); p.text(278, y + 17, x[0], "grey", 13, "end"); p.box(290, y, w, 24, "", h); p.text(298 + w, y + 17, f"{x[1]:,}", h, 14, bold=True)
    p.line(20, 206, 840, 206); p.text(20, 232, "Pages with OFFSET, while someone deletes 1 and 2", "grey", 14, bold=True)
    for i in range(8): p.box(20 + i * 44, 242, 38, 30, str(i + 1), "grey" if i < 2 else "green" if i < 4 or i > 5 else "red", dashed=i < 2)
    p.text(390, 252, "page 1 was 1 to 4. The rest moves up by two,", "grey", 13); p.text(390, 270, "so page 2 starts at 7. Nobody reads 5 and 6.", "red", 13, bold=True)
    p.text(20, 306, "Better: where id > last id order by id limit n.", "green", 14, bold=True); p.text(20, 330, "COPY to a staging table, then one upsert, in one transaction: fast and safe to repeat.", "blue", 14, bold=True)
    return p


def py24(m):
    p = Pic(860, 320, "The exit code is the only thing the scheduler reads")
    rows(p, 20, 24, (300, 100, 110, 160), [("what happened", "log says", "exit code", "scheduler shows")] + [("database down, only logged" if "only" in x[0] else x[0], *[str(c) for c in x[1:4]]) for x in recorded("PY-24", "exits")], {1: "green", 2: "orange", 3: "orange", 4: "red"}, h=36)
    p.text(706, 192, "nobody notices", "red", 14, bold=True)
    p.line(20, 220, 840, 220)
    for i, (a, b) in enumerate((("exit code", "0 only if it worked"), ("run id in each log line", "from alarm to log in one search"), ("age of the data", "rings even if no job started"))): p.box(20 + i * 276, 236, 262, 46, f"{a}\n{b}", "green")
    p.text(20, 310, "\"Handled\" means that something was done about it. Otherwise let the error through.", "blue", 14, bold=True)
    return p


def py25(m):
    p = Pic(860, 330, "What happens if it stops between two steps?")
    p.box(20, 60, 120, 60, "API page\n3 rows", "grey"); p.arrow(140, 90, 186, 90); p.box(190, 60, 120, 60, "check\neach row", "blue"); p.arrow(310, 90, 366, 90)
    p.box(370, 30, 330, 124, "", "green", dashed=True); p.text(535, 50, "one transaction", "green", 14, "middle", bold=True); p.box(384, 62, 96, 76, "orders\nupsert if\nnewer", "green", size=12); p.box(488, 62, 96, 76, "rejects\nwith\nreason", "orange", size=12); p.box(592, 62, 96, 76, "cursor", "green", size=13)
    p.arrow(700, 90, 746, 90, "blue"); p.text(752, 86, "next page", "blue", 14, bold=True)
    p.text(20, 146, "temporary error: wait, retry, at most 4 times", "grey", 13)
    p.line(20, 172, 840, 172); p.text(20, 200, "Stopped on purpose, then started again", "grey", 14, bold=True)
    for i, x in enumerate(recorded("PY-25", "crashes")): p.box(20 + i * 207, 212, 196, 66, f"{x[0]}\n{x[1]} orders, sum {x[2]:g}\n{x[4]} calls to the API", "green" if i == 0 else "blue", size=12)
    p.text(20, 308, "The result is the same every time. Rows first or cursor first in separate commits: twice, or lost.", "blue", 14, bold=True)
    return p


def _case_sql(n, name, block): return recorded_sql(f"{n}_case_{name}:{block}")


def money(v): return "" if v is None else f"{v:,.0f}" if v == int(v) else f"{v:,.2f}"


def case04(m):
    p = Pic(860, 330, "A refund after the payout is a new line, not a change of March")
    p.box(20, 40, 390, 180, "", "grey", dashed=True); p.text(36, 62, "March, closed and paid", "grey", 14, bold=True)
    p.box(440, 40, 400, 180, "", "blue", dashed=True); p.text(456, 62, "April, open", "blue", 14, bold=True)
    q = {(r[0], r[1]): r for r in _case_sql(70, "marketplace", "payouts")}
    for i, (t, v, h) in enumerate((("sales of S2", q["S2", "2026-03"][2], "green"), ("commission 12%", q["S2", "2026-03"][4], "orange"), ("paid out", q["S2", "2026-03"][5], "blue"))): p.box(36, 76 + i * 44, 200, 36, t, h, size=14); p.text(390, 100 + i * 44, money(v), h, 16, "end", bold=True)
    for i, (t, v, h) in enumerate((("refund of I4", q["S2", "2026-04"][3], "red"), ("commission returned", q["S2", "2026-04"][4], "green"), ("starts April with", q["S2", "2026-04"][5], "red"))): p.box(456, 76 + i * 44, 200, 36, t, h, size=14); p.text(820, 100 + i * 44, money(v), h, 16, "end", bold=True)
    p.text(20, 256, "One row per item: the refund would rewrite March, though the money has left.", "red", 14, bold=True)
    p.text(20, 284, "Ledger: every event is a line in its own month. Lines are only added, never joined.", "green", 14, bold=True)
    p.text(20, 312, "The rate is the one from the day of the sale, copied into the line.", "grey", 14)
    return p


def case06(m):
    p = Pic(860, 330, "A new reserve replaces the old one; it isn't added")
    p.text(20, 34, "Claim C2: accident November 2024, reported February 2025", "grey", 14, bold=True)
    for i, (d, r, pay) in enumerate((("Feb 2025", 5000, 0), ("Sep 2025", 8000, 0), ("Feb 2026", 4500, 3000))):
        x = 40 + i * 150; h = round(r / 60); g = round(pay / 60)
        p.box(x, 210 - h - g, 110, h, f"reserve\n{r:,}", "orange", size=13)
        if g: p.box(x, 210 - g, 110, g, f"paid {pay:,}", "blue", size=13)
        p.text(x + 55, 230, d, "grey", 13, "middle")
    p.text(520, 70, "End of 2025, adding all reserves:", "red", 14, bold=True); p.text(520, 94, "5,000 + 8,000 = 13,000", "red", 16, bold=True)
    p.text(520, 134, "End of 2025, the last one:", "green", 14, bold=True); p.text(520, 158, "8,000", "green", 16, bold=True)
    t = _case_sql(71, "insurance", "triangle"); p.line(20, 248, 840, 248)
    p.text(20, 276, f"Accident year 2024: {t[0][1]:,.0f} after year 1, {t[0][2]:,.0f} after year 2. C2 wasn't known at first.", "blue", 14, bold=True)
    p.text(20, 306, "2025 after year 2: empty and not 0. That time hasn't come yet.", "grey", 14)
    return p


def case08(m):
    p = Pic(860, 320, "The rate depends on who is counted")
    a, b, c = _case_sql(72, "logistics", "wrong_calendar_days")[0], _case_sql(72, "logistics", "wrong_delivered_only")[0], _case_sql(72, "logistics", "rate")[0]
    for i, (t, r, h, why) in enumerate((("delivered, calendar days", a, "red", "Friday's parcel seems late"), ("delivered, working days", b, "red", "the lost parcel is missing"), ("all that were due", c, "green", "nobody can hide"))):
        y = 34 + i * 62; p.text(20, y + 26, t, h, 15, bold=True)
        for k in range(r[0]): p.box(260 + k * 46, y, 40, 40, "", h, dashed=k >= r[1])
        p.text(470, y + 26, f"{r[1]} of {r[0]} = {r[2]:g}%", h, 17, bold=True); p.text(640, y + 26, why, "grey", 13)
    p.text(260, 226, "solid: on time    dashed: late or never arrived", "grey", 13)
    p.line(20, 242, 840, 242)
    p.text(20, 270, "Not in the rate, but shown: one parcel not due yet, one without a pickup scan.", "blue", 14, bold=True)
    p.text(20, 300, "The more parcels are lost, the better a rate over delivered parcels looks.", "grey", 14)
    return p


def case10(m):
    p = Pic(860, 330, "No sale with stock, or no sale without stock?")
    for i, (d, o, s, c) in enumerate(_case_sql(73, "inventory", "daily_stock")):
        x = 30 + i * 60; e = c <= 0 and s == 0
        p.box(x, 50, 54, 100, "empty" if e else f"sold\n{s}", "red" if e else "blue", dashed=e, size=13); p.text(x + 27, 170, d[:2], "grey", 12, "middle")
    p.text(30, 38, "Product A, 1 to 10 March", "grey", 14, bold=True); a, b = _case_sql(73, "inventory", "demand")
    p.text(650, 80, "sold 60", "blue", 16, bold=True); p.text(650, 106, "in 6 days", "blue", 14); p.text(650, 130, "4 days empty", "red", 14)
    p.line(20, 188, 840, 188)
    p.text(30, 218, f"60 / 10 days = {a[1]:g} a day: order at {a[3]:g}. Empty before the delivery comes.", "red", 15, bold=True)
    p.text(30, 246, f"60 / 6 days = {a[2]:g} a day: order at {a[4]:g}.", "green", 15, bold=True)
    p.text(30, 280, f"Product B always had stock. Its days without a sale are real zeros: {b[2]:g} a day.", "grey", 14)
    p.text(30, 308, "Empty shelf, low forecast, small order, empty shelf: the mistake feeds itself.", "orange", 14, bold=True)
    return p


def case14(m):
    p = Pic(860, 330, "The totals agree, and three payments are wrong"); t = _case_sql(74, "payments", "wrong_totals")
    p.box(20, 40, 180, 60, f"our books\n{money(t[0][1])}", "blue", size=16); p.text(224, 78, "=", "grey", 24, bold=True); p.box(256, 40, 180, 60, f"processor\n{money(t[1][1])}", "blue", size=16)
    p.text(460, 64, "Equal by chance:", "red", 15, bold=True); p.text(460, 90, "70 missing = 65 too many + 5 too high", "red", 14)
    d = _case_sql(74, "payments", "reconcile"); hue = {"P4": "orange", "P5": "grey", "P6": "red", "P7": "red"}
    rows(p, 20, 124, (90, 90, 90, 230), [("payment", "ours", "theirs", "status")] + [(r[0], money(r[1]) or "none", money(r[2]) or "none", r[3]) for r in d], {i + 1: hue[r[0]] for i, r in enumerate(d)})
    for i, t in enumerate(("whose amount is right?", "wait two days", "charged without an order: act today", "delivered, but we won't be paid")): p.text(536, 174 + i * 30, t, hue[d[i][0]], 13)
    p.text(20, 308, "Compare each payment with a full join. A total only proves that errors cancel out.", "green", 14, bold=True)
    return p


def case16(m):
    p = Pic(860, 330, "From 31 March to 30 June, each step has a name"); b = {r[0]: r[2] for r in _case_sql(75, "b2b", "movements")}; s, _, e = _case_sql(75, "b2b", "bridge_check")[0]
    y = lambda v: 220 - (v - 250) * .45
    p.box(20, y(s), 90, 220 - y(s), f"{s}", "blue", size=16); p.text(65, 240, "31 March", "grey", 13, "middle"); at = s
    for i, (k, h) in enumerate((("new", "green"), ("increased", "green"), ("decreased", "orange"), ("won", "blue"), ("lost", "red"))):
        v = b[k]; x = 130 + i * 98; p.box(x, y(max(at, at + v)), 80, abs(v) * .45, f"{v:+d}" if abs(v) > 45 else "", h, size=13); p.text(x + 40, 240, k, h, 13, "middle"); at += v
    p.box(625, y(e), 90, 220 - y(e), f"{e}", "blue", size=16); p.text(670, 240, "30 June", "grey", 13, "middle")
    w = _case_sql(75, "b2b", "wrong_from_current")[0]; p.text(20, 276, f"31 March, calculated from today's CRM: {w[1]}. Deals closed since then have vanished.", "red", 14, bold=True)
    p.text(20, 304, "Columns start at 250. One deal was created and lost in between: it's in neither snapshot.", "grey", 13)
    return p


def case19(m):
    p = Pic(860, 330, "What was booked on that day, not what is booked today"); good = _case_sql(76, "travel", "on_the_books"); bad = _case_sql(76, "travel", "wrong_on_the_books")
    p.text(20, 34, "Flight F1, bookings on hand", "grey", 14, bold=True); X = lambda i: 80 + i * 150; Y = lambda v: 210 - v * 45
    for data, h, dash in ((bad, "red", True), (good, "green", False)):
        for i in range(3): p.line(X(i), Y(data[i][1]), X(i + 1), Y(data[i + 1][1]), h, dash)
    for i, r in enumerate(good):
        p.text(X(i), 234, f"{r[0]} days", "grey", 13, "middle"); p.box(X(i) - 14, Y(r[1]) - 14, 28, 28, str(r[1]), "green", size=14)
        if bad[i][1] != r[1]: p.box(X(i) - 14, Y(bad[i][1]) - 14, 28, 28, str(bad[i][1]), "red", size=14)
    p.text(590, 90, "B2 was booked in February", "green", 14, bold=True); p.text(590, 112, "and cancelled on 20 April.", "green", 14, bold=True); p.text(590, 146, "Filter “not cancelled” removes", "red", 14); p.text(590, 166, "it from the past as well.", "red", 14)
    p.line(20, 252, 840, 252); a = [r for r in _case_sql(76, "travel", "allocate") if r[0] == "B3"]
    p.text(20, 280, "One price, three flights: 100.00 = " + " + ".join(f"{r[3]:.2f}" for r in a), "blue", 15, bold=True)
    p.text(20, 308, "Divide in whole cents. The cent that is left goes to the largest remainder.", "grey", 14)
    return p


def case20(m):
    p = Pic(860, 330, "Three receipts bring the budget along three times")
    p.box(20, 90, 130, 50, "budget Sales\n1,200", "blue", size=14)
    for i, v in enumerate((300, 500, 200)): p.box(250, 40 + i * 56, 120, 44, f"receipt {v}", "grey", size=14); p.arrow(150, 115, 246, 62 + i * 56, "red")
    p.box(420, 90, 170, 50, "3 × 1,200 = 3,600", "red", size=15); p.arrow(374, 115, 416, 115, "red"); p.text(612, 120, "joined line by line", "red", 14, bold=True)
    p.line(20, 214, 840, 214); d = _case_sql(77, "finance", "budget_vs_actual")
    rows(p, 20, 226, (80, 80, 80, 130), [("dept", "budget", "actual", "status")] + [(r[0], money(r[1]), money(r[2]), r[4]) for r in d], {1: "orange", 2: "red", 3: "red", 4: "green"}, h=20, size=12)
    p.text(420, 246, "First one row per department and month,", "green", 14, bold=True); p.text(420, 268, "then a full join.", "green", 14, bold=True); p.text(420, 300, "An inner join would hide HR and Lab.", "grey", 14)
    return p


def case21(m):
    p = Pic(860, 330, "The shares, the idle part and the rest add up to the bill"); d = {r[0]: r for r in _case_sql(78, "finops", "allocated")}; c = _case_sql(78, "finops", "check")[0]
    x = 20; hue = {"ads": "blue", "ml": "blue", "web": "blue", "idle": "orange", "not assigned": "red"}
    p.text(20, 34, f"Bill: {money(c[0])}", "grey", 15, bold=True)
    for k in ("ads", "web", "ml", "idle", "not assigned"):
        w = d[k][3] * 3.6; p.box(round(x, 1), 46, round(w, 1), 60, f"{k}\n{money(d[k][3])}" if k != "not assigned" else money(d[k][3]), hue[k], size=14); x += w
    p.text(840, 126, "not assigned", "red", 13, "end")
    p.line(20, 144, 840, 144); p.text(20, 172, "Shared cluster: cost 100, capacity 100 hours, used 70", "grey", 14, bold=True)
    u = {r[0]: r[1] for r in _case_sql(78, "finops", "wrong_usage_only")}
    p.text(20, 204, f"Divided by usage: ads pays {u['ads']:.2f} for 30 hours. The idle part is hidden,", "red", 14, bold=True); p.text(20, 224, f"and the sum is {sum(u.values()):.2f}.", "red", 14, bold=True)
    p.text(20, 258, "Divided by capacity: ads pays 30, and 30 of idle time is visible.", "green", 14, bold=True)
    p.text(20, 300, f"Only tagged costs would show {money(c[2])} of {money(c[0])}. The missing part must be a line.", "grey", 14)
    return p


def case22(m):
    p = Pic(860, 330, "Weight each reading by how long it was valid"); s = _case_sql(79, "iot", "intervals")
    p.text(20, 32, "Sensor T1, one hour. Limit: 8 degrees", "grey", 14, bold=True); X = lambda t: 40 + int(t[3:]) * 11; Y = lambda v: 200 - v * 13
    for a, b, v, n in s: p.box(X(a), Y(v), max(9, n * 11 - 2), v * 13, f"{v:g}°" if n > 5 else "", "red" if v > 8 else "blue", size=13)
    p.box(X("00:44"), Y(4), 174, 52, "unknown", "grey", dashed=True, size=13); p.line(40, Y(8), 700, Y(8), "red")
    p.text(706, Y(8) + 5, "8 degrees", "red", 13); p.text(40, 218, "00:00", "grey", 12); p.text(700, 218, "01:00", "grey", 12, "end")
    a = {r[0]: r for r in _case_sql(79, "iot", "wrong_average")}; w = {r[0]: r for r in _case_sql(79, "iot", "weighted")}
    p.text(20, 248, f"Average of the readings: {a['T1'][2]}. Warm minutes send more often.", "red", 14, bold=True)
    p.text(20, 274, f"Average over time: {w['T1'][1]}, with {w['T1'][4]} minutes above 8 degrees and {w['T1'][3]:g}% known.", "green", 14, bold=True)
    p.text(20, 304, f"Sensor T2 shows a perfect {w['T2'][1]:g}, but only {w['T2'][3]:g}% of the hour is known. Worry about that one.", "orange", 14, bold=True)
    return p


def case01(m):
    p = Pic(860, 330, "Two shipments times two refunds make four rows")
    p.box(20, 80, 130, 56, "order line\n2 × 50 = 100", "blue", size=14)
    for i, t in enumerate(("shipped 1\n2 March", "shipped 1\n5 March")): p.box(220, 40 + i * 80, 120, 56, t, "green", size=14); p.arrow(150, 108, 216, 68 + i * 80)
    for i, t in enumerate(("refund 50\nin the store", "refund 45\nby post")): p.box(420, 40 + i * 80, 120, 56, t, "orange", size=14)
    for a in (68, 148):
        for b in (68, 148): p.arrow(340, a, 416, b, "red")
    w = _case_sql(80, "retail", "wrong_everything_joined")[0]; e = _case_sql(80, "retail", "order_events"); s = [sum(r[i] for r in e) for i in (1, 2, 3)]
    rows(p, 580, 40, (110, 75, 75), [("", "joined", "right")] + [(n, money(w[i]), money(s[i])) for i, n in enumerate(("ordered", "shipped", "refunded"))] + [("shipping", money(w[3]), "16")], {i: "red" for i in range(1, 5)}, h=28)
    p.line(20, 220, 840, 220); p.text(20, 250, "Three events, three facts. Put them below each other, then add.", "green", 15, bold=True)
    b = {r[0]: r for r in _case_sql(80, "retail", "by_channel")}
    p.text(20, 280, f"Stores took back {money(b['store'][2])}, all of it bought on the web. Keep both channels: sold in, returned in.", "blue", 14, bold=True)
    p.text(20, 308, "Ordered in March and shipped in April: each event counts in its own month.", "grey", 14)
    return p


def case07(m):
    p = Pic(860, 330, "Booked isn't used, and hidden isn't secret"); X = lambda t: 70 + (t - 540) * 1.55
    p.text(20, 26, "Room R1, 9:00 to 12:00", "grey", 14, bold=True)
    for s, e, y, t, h, d in ((540, 570, 38, "V1", "green", 0), (560, 600, 70, "V2", "green", 0), (600, 630, 38, "no show", "red", 1), (690, 750, 38, "V4", "green", 0)): p.box(X(s), y, (e - s) * 1.55, 28, t, h, dashed=bool(d), size=10 if d else 12)
    p.line(X(720), 72, X(720), 130); p.text(X(720) + 34, 88, "closed", "grey", 12)
    for s, e in ((540, 600), (690, 720)): p.box(X(s), 104, (e - s) * 1.55, 22, "used", "blue", size=11)
    w, g = {r[0]: r for r in _case_sql(81, "healthcare", "wrong_sum_of_minutes")}, {r[0]: r for r in _case_sql(81, "healthcare", "busy_minutes")}
    p.text(480, 50, f"R1 booked {w['R1'][2]:g}%, used {g['R1'][2]:g}%", "blue", 16, bold=True); p.text(480, 78, f"R2 booked {w['R2'][2]:g}%, used {g['R2'][2]:g}%", "blue", 16, bold=True); p.text(480, 106, "No new building needed.", "grey", 14)
    p.line(20, 146, 840, 146); a, b = [r for r in _case_sql(81, "healthcare", "wrong_small_groups") if r[0] == "North"], [r for r in _case_sql(81, "healthcare", "protected") if r[0] == "North"]; f = lambda v: "hidden" if v is None else str(v)
    for x, d, h, t in ((20, a, "red", "One value hidden"), (330, b, "green", "Two values hidden")):
        p.text(x, 172, t, h, 15, bold=True); rows(p, x, 182, (90, 100), [("diagnosis", "patients")] + [(r[1], f(r[2])) for r in d] + [("total", d[0][3])], {1: "blue" if d[0][2] else h, 2: "blue", 3: h, 4: "grey"}, h=25)
    p.text(222, 250, "21 − 12 − 7", "red", 14, bold=True); p.text(222, 272, "= 2", "red", 15, bold=True)
    p.text(540, 240, "Only the sum of both is known: 9.", "green", 14, bold=True); p.text(540, 266, "Check every total and every", "grey", 13); p.text(540, 284, "second table as well.", "grey", 13)
    return p


def case09(m):
    p = Pic(860, 330, "Count tests, units or first attempts: three answers")
    p.text(110, 30, "station 1", "grey", 14, bold=True); p.text(330, 30, "station 2", "grey", 14, bold=True)
    for i, (u, a, b, t, h) in enumerate((("U1", "p", "p", "clean", "green"), ("U2", "fp", "p", "repaired", "orange"), ("U3", "p", "ffp", "repaired twice", "orange"), ("U4", "ff", "", "scrapped", "red"), ("U5", "p", "p", "clean", "green"))):
        y = 40 + i * 34; p.text(30, y + 20, u, "grey", 14, bold=True)
        for x, s in ((110, a), (330, b)):
            for k, c in enumerate(s): p.box(x + k * 56, y, 50, 28, "ok" if c == "p" else "fail", "green" if c == "p" else "red", size=12)
        p.text(520, y + 20, t, h, 14, bold=True)
    w = _case_sql(82, "manufacturing", "wrong_tests")[0]; s = _case_sql(82, "manufacturing", "station_yield")[0]; l = _case_sql(82, "manufacturing", "line_yield")[0]
    p.line(20, 218, 840, 218); p.text(20, 246, f"Station 1: passed tests {w[3]:g}%.  Good in the end {s[5]:g}%.  Good at once {s[3]:g}%.", "blue", 15, bold=True)
    p.text(20, 276, f"Whole line: {l[3]:g}% finished, but only {l[4]:g}% without any repair. The customer sees the first, we pay for the second.", "green", 14, bold=True)
    p.text(20, 306, "U4 never reached station 2, so it doesn't count there.", "grey", 14)
    return p


def case11(m):
    p = Pic(860, 330, "Who installed yesterday can't be back after seven days"); d = {(r[0], r[1]): r for r in _case_sql(83, "gaming", "retention")}
    p.text(20, 34, "Data until 8 March", "grey", 14, bold=True); cells = [("installed", "players", "day 1", "day 7")]
    for c, n in (("01 Mar", 4), ("02 Mar", 2), ("07 Mar", 2)): cells.append((c, n, f"{d[c, 1][3]} of {n}", f"{d[c, 7][3]} of {n}" if (c, 7) in d else "not yet"))
    rows(p, 20, 46, (110, 90, 100, 100), cells, {1: "green", 2: "blue", 3: "blue"}, h=36, size=14)
    w = _case_sql(83, "gaming", "wrong_retention")[0]; t = {r[0]: r for r in _case_sql(83, "gaming", "retention_total")}
    p.text(460, 80, f"All players: {w[1]} of {w[0]} = {w[2]:g}%", "red", 16, bold=True); p.text(460, 104, "falls with every campaign", "red", 13)
    p.text(460, 142, f"Old enough: {t[7][2]} of {t[7][1]} = {t[7][3]:g}%", "green", 16, bold=True); p.text(460, 166, "“not yet” isn't 0", "green", 13)
    p.line(20, 212, 840, 212)
    p.text(20, 242, "Nine questions about retention, 5 million events", "grey", 14, bold=True)
    p.text(20, 270, "Simple join: filters events while reading.  Bitmap per player: must shuffle all events first.", "blue", 14, bold=True)
    p.text(20, 300, "The clever version was not faster. It pays off only if the bitmap is stored and used again.", "orange", 14, bold=True)
    return p


def case12(m):
    p = Pic(860, 330, "Who used the tablet in between?"); X = lambda h: 60 + (h - 10) * 190
    p.text(20, 30, "Device D3", "grey", 14, bold=True)
    for a, b, t, h, d in ((10, 10.4, "Ben", "blue", 0), (10.5, 11.9, "nobody signed in, 10:30: Ben", "blue", 1), (12, 12.4, "Cleo", "green", 0), (12.5, 13.6, "12:30: Cleo", "green", 1)): p.box(X(a), 44, round((b - a) * 190), 44, t, h, dashed=bool(d), size=13)
    p.text(60, 110, "dashed: assigned to the last member signed in. A rule and not a fact, so store the method.", "grey", 13)
    w = _case_sql(84, "social", "wrong_active")[0][0]; g = _case_sql(84, "social", "active")[0]
    p.text(20, 146, f"account or device: {w} “people”", "red", 16, bold=True); p.text(330, 146, f"assigned first: {g[0]} people and {g[1]} unknown device", "green", 16, bold=True)
    p.line(20, 168, 840, 168); a, b = _case_sql(84, "social", "wrong_engagement")[0], _case_sql(84, "social", "engagement")[0]
    p.text(20, 196, "Post X1", "grey", 14, bold=True)
    for i in range(3): p.box(20 + i * 62, 208, 56, 30, "like", "blue", size=12)
    for i in range(2): p.box(20 + i * 62, 246, 56, 30, "text", "orange", size=12)
    p.text(230, 228, f"joined: {a[1]} likes and {a[2]} comments, 3 × 2", "red", 15, bold=True); p.text(230, 262, f"below each other: {b[1]} likes and {b[2]} comments from {b[3]} people", "green", 15, bold=True)
    p.text(20, 310, "Six active people, or three? The number for investors needs a definition first.", "blue", 14, bold=True)
    return p


def case15(m):
    p = Pic(860, 330, "One shared address joins strangers")
    for i, (r, n) in enumerate((("A1", "Mia Berg"), ("A2", "no name"), ("A3", "M. Berg"))): p.box(20 + i * 180, 40, 100, 50, f"{r}\n{n}", "green", size=13)
    p.arrow(120, 65, 196, 65, "green"); p.arrow(300, 65, 376, 65, "green"); p.text(160, 34, "same e-mail", "green", 12, "middle"); p.text(340, 34, "same phone", "green", 12, "middle")
    p.text(500, 60, "A1 and A3 share nothing.", "green", 14, bold=True); p.text(500, 80, "A2 connects them: one person.", "green", 14)
    p.box(200, 124, 150, 40, "info@firm.org", "red", size=14)
    for i, (r, n) in enumerate((("A4", "Tom Lind"), ("A5", "Eva Roth"), ("A6", "Leo Falk"))): p.box(20 + i * 180, 200, 110, 46, f"{r}\n{n}", "blue", size=13); p.arrow(240 + i * 35, 164, 75 + i * 180, 196, "red", dashed=True)
    p.box(560, 200, 110, 46, "A7\nLeo Falk", "blue", size=13); p.arrow(490, 223, 556, 223, "green"); p.text(700, 228, "same phone", "green", 12)
    w = _case_sql(85, "customer360", "wrong_all_links"); g = _case_sql(85, "customer360", "people")
    p.text(500, 134, "Three different names use it.", "red", 14, bold=True); p.text(500, 156, "So it connects nobody.", "red", 14)
    p.text(20, 280, f"All links: {len(w)} people. Without shared values: {len(g)} people.", "blue", 15, bold=True)
    p.text(20, 308, "Orders keep the source record. A map says who it is, so every merge can be undone.", "grey", 14)
    return p


def case17(m):
    p = Pic(860, 330, "Order, receipt and invoice must agree before we pay"); d = _case_sql(86, "procurement", "three_way")
    rows(p, 20, 30, (60, 90, 90, 90, 230), [("order", "ordered", "received", "invoiced", "decision")] + [tuple(r) for r in d], {1: "green", 2: "orange", 3: "red", 4: "red", 5: "red"}, h=32, size=14)
    a = _case_sql(86, "procurement", "amounts")[0]; p.text(610, 70, f"Invoiced: {money(a[0])}", "grey", 16, bold=True); p.text(610, 100, f"Can be paid: {money(a[1])}", "green", 16, bold=True)
    p.text(610, 150, "P5: N6 and N-6 are", "red", 14, bold=True); p.text(610, 172, "the same bill, sent twice.", "red", 14, bold=True)
    p.line(20, 238, 840, 238); w = {r[0]: r for r in _case_sql(86, "procurement", "wrong_joined")}["P5"]
    p.text(20, 266, f"All joined, P5 shows received {w[1]} and invoiced {w[2]}. They agree, so the double bill is hidden.", "red", 14, bold=True)
    p.text(20, 292, "The second invoice doubled the receipt too. First one row per order line, for each source.", "green", 14, bold=True)
    p.text(20, 316, "The control must run before the payment. A dashboard only shows yesterday's mistakes.", "grey", 13)
    return p


def case23(m):
    p = Pic(860, 330, "A job that ends isn't always a person who leaves"); X = lambda k: 90 + k * 40
    p.text(20, 28, "Jobs in 2025, by month", "grey", 14, bold=True)
    for i, (n, bars_, t, h) in enumerate((("E2", ((0, 3, "Sales", "blue"), (3, 12, "Ops", "green")), "moved", "blue"), ("E3", ((0, 6, "Sales", "blue"),), "left", "red"), ("E4", ((1, 9, "Ops", "green"),), "left", "red"), ("E6", ((0, 2, "Ops", "green"), (5, 12, "Ops", "green")), "came back", "orange"))):
        y = 42 + i * 38; p.text(30, y + 20, n, "grey", 14, bold=True)
        for a, b, d, hue in bars_: p.box(X(a), y, (b - a) * 40 - 3, 28, d, hue, size=12)
        p.text(590, y + 20, t, h, 15, bold=True)
    w = {r[0]: r for r in _case_sql(87, "hr", "wrong_leavers")}; a = {r[0]: r for r in _case_sql(87, "hr", "attrition")}
    p.line(20, 206, 840, 206); p.text(20, 236, f"Four jobs ended. Two people left the company.", "blue", 15, bold=True)
    p.text(20, 264, f"Sales, ended jobs by people today: {w['Sales'][1]} of {w['Sales'][2]} = 200%", "red", 14, bold=True)
    p.text(20, 290, f"Company, leavers by average headcount: {a['company'][1]} of {a['company'][2]} = {a['company'][3]}%", "green", 14, bold=True)
    p.text(20, 316, "In a team this small, every percentage is a person. Don't show it.", "grey", 14)
    return p


def case24(m):
    p = Pic(860, 330, "Each fault has an address"); o = {r[0]: r for r in _case_sql(88, "rag", "where_it_fails")}
    for i, (t, h) in enumerate((("question", "grey"), ("search", "blue"), ("model", "blue"), ("answer", "grey"))):
        p.box(20 + i * 210, 36, 130, 46, t, h, size=15)
        if i < 3: p.arrow(150 + i * 210, 59, 226 + i * 210, 59)
    for x, y, k, h, t in ((230, 100, "search: document not found", "red", "document not found"), (440, 100, "refused, though found", "orange", "refused, though found"), (440, 140, "invented: no document has it", "red", "invented an answer"),
                          (650, 100, "rightly refused", "green", "rightly refused"), (650, 140, "correct", "green", "correct")): p.box(x, y, 190, 34, f"{t}: {o[k][2]}", h, size=12)
    r = _case_sql(88, "rag", "retrieval"); w = _case_sql(88, "rag", "wrong_one_score")[0]; a, b = _case_sql(88, "rag", "wrong_latency")[0][0], _case_sql(88, "rag", "latency")[0][0]
    p.line(20, 226, 840, 226); p.text(20, 254, f"One score says {w[0]:g}% correct. It doesn't say what to repair.", "red", 14, bold=True)
    p.text(20, 280, "Right document found:  " + ",  ".join(f"top {x[0]}: {x[3]:g}%" for x in r), "blue", 14, bold=True)
    p.text(20, 308, f"Slowest parts added up: {a:,} ms. Slowest question: {b:,} ms. They belong to different questions.", "grey", 14)
    return p


def case25(m):
    p = Pic(860, 330, "Equal totals prove little; so does “every row differs”"); t = _case_sql(89, "migration", "wrong_totals"); s = _case_sql(89, "migration", "wrong_strict")[0][0]
    p.box(20, 36, 220, 62, f"old: {t[0][1]} rows, {t[0][2]:g}\nnew: {t[1][1]} rows, {t[1][2]:g}", "red", size=15); p.text(20, 122, "looks finished", "red", 14, bold=True)
    p.box(20, 146, 220, 48, f"strict: {s} of {s} rows differ", "red", size=15); p.text(20, 216, "looks hopeless", "red", 14, bold=True)
    p.arrow(250, 116, 316, 116, "green"); p.text(330, 30, "Classify each row", "green", 15, bold=True)
    d = _case_sql(89, "migration", "classified"); hue = lambda k: "green" if k.startswith("explained") else "red"
    for i, r in enumerate(sorted(d, key=lambda r: r[0].startswith("explained"))): p.box(330, 42 + i * 31, 260, 27, f"{r[0]}: id {r[2]}", hue(r[0]), size=13)
    p.text(610, 78, "three real errors", "red", 15, bold=True); p.text(610, 98, "+4 and −60 and +56 = 0", "red", 14); p.text(610, 170, "agreed with the business", "green", 15, bold=True)
    p.line(20, 246, 840, 246); x = _case_sql(89, "migration", "day_shift")[0]
    p.text(20, 274, f"Harmless per row, wrong per day: 1 March has {x[1]} sale in local time and {x[2]} in UTC.", "orange", 14, bold=True)
    p.text(20, 304, "A migration is finished when the old job is turned off, not when the new one is built.", "blue", 14, bold=True)
    return p
