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
