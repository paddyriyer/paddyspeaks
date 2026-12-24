"""Editable PowerPoint decks from the module sources: real text, real tables, native shapes for the diagram."""
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

import visuals

INK, MUTED, ACCENT, PAPER = (RGBColor.from_string(c) for c in ("26221C", "5C574F", "8A5F14", "FFFDF9"))
SW, SH, MX = Inches(13.333), Inches(7.5), Inches(.7)
CW = SW - 2 * MX


def plain(s):
    """Markdown to slide text. Inline code keeps its asterisks (`* ` is a plan prefix, count(*) is SQL)."""
    parts = re.split(r"`([^`]*)`", s)
    parts[::2] = [re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"\*\*|(?<!\w)\*(?=\S)|(?<=\S)\*(?!\w)", "", p)) for p in parts[::2]]
    return "".join(parts)


def blocks(text):
    """Yield (kind, value): p, li, table, code, h."""
    lines, i = text.splitlines(), 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"): j += 1
            yield "code", lines[i + 1:j]; i = j + 1
        elif l.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"): j += 1
            rows = [[plain(c.strip()) for c in r.strip().strip("|").split("|")] for r in lines[i:j]]
            yield "table", [rows[0]] + rows[2:]; i = j
        elif l.startswith("### "): yield "h", plain(l[4:]); i += 1
        elif re.match(r"^(\d+\.|-) ", l):
            t = l
            while i + 1 < len(lines) and lines[i + 1].startswith("  "): i += 1; t += " " + lines[i].strip()
            yield "li", plain(re.sub(r"^- ", "• ", t)); i += 1
        elif l.strip():
            t = l
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(```|\||###|\d+\. |- )", lines[i + 1]): i += 1; t += " " + lines[i]
            yield "p", plain(t); i += 1
        else: i += 1


class Deck:
    def __init__(self, meta):
        self.p = Presentation(); self.p.slide_width, self.p.slide_height = SW, SH
        self.meta, self.n = meta, 0

    def slide(self, title, size=30):
        s = self.p.slides.add_slide(self.p.slide_layouts[5]); self.n += 1
        s.background.fill.solid(); s.background.fill.fore_color.rgb = PAPER
        t = s.shapes.title; t.left, t.top, t.width, t.height = MX, Inches(.4), CW, Inches(.95)
        f = t.text_frame; f.word_wrap, f.vertical_anchor = True, MSO_ANCHOR.MIDDLE; f.text = title
        f.paragraphs[0].alignment = 1; r = f.paragraphs[0].runs[0].font; r.size, r.bold, r.name, r.color.rgb = Pt(size), True, "Georgia", INK
        self.txt(s, f"{self.meta['id']} · {self.meta['title']}", MX, Inches(7.0), Inches(11), Inches(.3), 11, MUTED)
        self.txt(s, str(self.n), SW - MX - Inches(.6), Inches(7.0), Inches(.6), Inches(.3), 11, MUTED)
        return s

    def txt(self, s, text, x, y, w, h, size, color=INK, font="Calibri", bold=False):
        f = s.shapes.add_textbox(x, y, w, h).text_frame; f.word_wrap = True
        for i, l in enumerate(text if isinstance(text, list) else [text]):
            p = f.paragraphs[0] if i == 0 else f.add_paragraph(); r = p.add_run(); r.text = l
            r.font.size, r.font.color.rgb, r.font.name, r.font.bold = Pt(size), color, font, bold
            if font == "Calibri" and i: p.space_before = Pt(8)
        return f

    @staticmethod
    def lines(t, width_in, pt): return max(1, -(-len(t) * pt * .48 // (width_in * 72)))

    def flow(self, title, text, notes=""):
        """Lay blocks top to bottom; start a continuation slide when the page is full."""
        s, y, top, limit, head = None, 0, 1.5, 6.85, title
        def new(t):
            nonlocal s, y
            s, y = self.slide(t), top
            if notes: s.notes_slide.notes_text_frame.text = notes
        W = CW / 914400
        items = list(blocks(text)); tall = lambda v: self.lines(v, W, 18) * .31 + .12
        def tail(i):
            """Height of what follows, if it is only a little text: it must not end up alone on a slide."""
            rest = []
            for kind, v in items[i + 1:]:
                if kind == "h": break
                if kind not in ("p", "li"): return 0
                rest.append(tall(v))
            return sum(rest) if sum(rest) < .9 else 0
        for i, (kind, v) in enumerate(items):
            if kind == "h": head = v; s = None; continue
            if s is None: new(head)
            if kind in ("p", "li"):
                h = tall(v)
                if y + h > limit or (y > top and y + h + tail(i) > limit): new(head + " (continued)")
                self.txt(s, v, MX, Inches(y), CW, Inches(h), 18); y += h
            elif kind == "code":
                size = 14 if max(map(len, v)) <= 94 and len(v) <= 20 else 11
                h = sum(max(1, -(-len(l) // (94 if size == 14 else 118))) for l in v) * size * 1.22 / 72 + .3
                if y + h > limit and y > top: new(head + " (continued)")
                b = s.shapes.add_shape(1, MX, Inches(y), CW, Inches(h)); b.fill.solid(); b.fill.fore_color.rgb = RGBColor.from_string("F1EEE8"); b.line.fill.background(); b.shadow.inherit = False
                self.txt(s, v, MX + Inches(.1), Inches(y + .08), CW - Inches(.2), Inches(h - .1), size, INK, "Consolas"); y += h + .15
            else:
                n = len(v[0]); wt = [min(60, max(11, max(len(r[c]) for r in v))) for c in range(n)]; ws = [W * w / sum(wt) for w in wt]
                hs = [max(self.lines(c, ws[i] - .2, 14) for i, c in enumerate(r)) * .235 + .13 for r in v]
                k = 1
                while k < len(v):
                    if y + hs[0] + hs[k] > limit: new(head + " (continued)")
                    j, h = k, hs[0]
                    while j < len(v) and y + h + hs[j] <= limit: h += hs[j]; j += 1
                    j = max(j, k + 1); rows, rh = [v[0]] + v[k:j], [hs[0]] + hs[k:j]
                    t = s.shapes.add_table(len(rows), n, MX, Inches(y), CW, Inches(sum(rh))).table
                    for c in range(n): t.columns[c].width = Emu(int(ws[c] * 914400))
                    for a, r in enumerate(rows):
                        t.rows[a].height = Inches(rh[a])
                        for c, cell in enumerate(r):
                            q = t.cell(a, c); q.text = cell; q.fill.solid(); q.fill.fore_color.rgb = RGBColor.from_string("E9E2D3" if a == 0 else "FFFDF9")
                            q.margin_top = q.margin_bottom = Inches(.04); q.vertical_anchor = MSO_ANCHOR.MIDDLE
                            for p in q.text_frame.paragraphs:
                                for run in p.runs: run.font.size, run.font.bold, run.font.color.rgb = Pt(14), a == 0, INK
                    y += sum(rh) + .2; k = j


def write(out, parse, metric, parse_case, phase_info):
    from pathlib import Path
    out.mkdir(parents=True, exist_ok=True)
    for path in sorted((Path(__file__).parent / "modules").glob("*.md")):
        meta, sec, ups, cards, labs = parse(path)
        d = Deck(meta)
        s = d.slide(meta["title"], 40); s.shapes.title.top, s.shapes.title.height = Inches(2.1), Inches(1.6)
        d.txt(s, meta["summary"], MX, Inches(3.8), Inches(10.5), Inches(1), 22, MUTED)
        d.txt(s, f"{meta['area']} · about {meta['minutes']} minutes · evidence: {meta['evidence']}", MX, Inches(5.1), CW, Inches(.4), 16, ACCENT)
        d.flow("The question", sec["Candidate"])
        pic = getattr(visuals, meta["visual"])(metric)
        s = d.slide(pic.claim, 24); k = min(CW / pic.w, Inches(5.35) / pic.h); pic.pptx(s, (SW - pic.w * k) / 2, Inches(1.5), pic.w * k)
        d.flow("How it works", sec["Learn"]); d.flow("The answer that sounds right", sec["Trap"]); d.flow("A correct answer", sec["Solution"])
        for k in sec:
            if k not in ("Candidate", "Learn", "Trap", "Solution", "Followups", "Cards", "References"): d.flow(k, sec[k])
        for i, (q, a) in enumerate(ups, 1):
            s = d.slide(f"Follow-up {i}"); d.txt(s, plain(q), MX, Inches(2.2), Inches(11), Inches(3), 28)
            d.txt(s, "Answer in the speaker notes", MX, Inches(6.4), Inches(6), Inches(.4), 14, MUTED); s.notes_slide.notes_text_frame.text = plain(" ".join(a.split()))
        d.flow("References", re.sub(r"\[([^\]]+)\]\((/?[^)]+)\)", lambda m: f"{m[1]}: {'https://paddyspeaks.com' if m[2][0] == '/' else ''}{m[2]}", sec["References"]))
        d.p.save(out / f"{meta['id'].lower()}.pptx"); print("deck", meta["id"], d.n, "slides")
    for path in sorted((Path(__file__).parent / "cases").glob("*.md")):
        meta, phases, cards, labs, refs = parse_case(path)
        d = Deck(meta)
        s = d.slide(meta["title"], 40); s.shapes.title.top, s.shapes.title.height = Inches(2.1), Inches(1.6)
        d.txt(s, meta["summary"], MX, Inches(3.8), Inches(10.5), Inches(1), 22, MUTED)
        d.txt(s, f"Integrated case · eight phases · about {meta['minutes']} minutes · 100 points", MX, Inches(5.1), CW, Inches(.4), 16, ACCENT)
        for i, ((name, comp, pts), (ask, answer)) in enumerate(zip(phase_info, phases), 1):
            d.flow(f"Phase {i}: {name} ({pts} points)", ask)
            if i == 3:
                pic = getattr(visuals, meta["visual"])(metric)
                s = d.slide(pic.claim, 24); k = min(CW / pic.w, Inches(5.35) / pic.h); pic.pptx(s, (SW - pic.w * k) / 2, Inches(1.5), pic.w * k)
            d.flow(f"Phase {i}: a strong answer", answer)
        d.p.save(out / f"{meta['id'].lower()}.pptx"); print("deck", meta["id"], d.n, "slides")
