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
