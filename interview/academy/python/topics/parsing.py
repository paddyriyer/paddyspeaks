"""PY-06: reading text that people and other systems produced. Run directly to record evidence/PY-06/."""
import csv, io, json, re, time
from decimal import Decimal, InvalidOperation
from pathlib import Path

GROUPED = {".": re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?"), ",": re.compile(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:,\d+)?")}


def parse_amount(text: str, decimal_mark: str = ".") -> Decimal:
    """The caller states the decimal mark; it is never guessed. "1,234" is 1234 in one country and 1.234 in another."""
    s = text.strip()
    negative = s.startswith("(") and s.endswith(")")        # accountants write -45.00 as (45.00)
    if negative: s = s[1:-1]
    if not GROUPED[decimal_mark].fullmatch(s): raise ValueError(f"amount_format: {text!r}")
    s = s.replace("," if decimal_mark == "." else ".", "").replace(",", ".")
    return -Decimal(s) if negative else Decimal(s)


def wrong_amount(text: str) -> float:
    return float(re.sub(r"[^0-9.]", "", text))              # drops the sign, the brackets, the comma and the exponent


def read_rows(raw: bytes, columns: list[str]):
    """Yields (line number, row, None) or (line number, None, reason). One bad line never stops the file."""
    text = raw.decode("utf-8-sig", errors="replace")        # -sig removes the invisible mark Excel puts first
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = next(reader)
    if header != columns: raise ValueError(f"header changed: {header}")      # the file is wrong, not one row
    while True:
        start = reader.line_num + 1
        try: row = next(reader)
        except StopIteration: return
        except csv.Error as e: yield start, None, f"csv: {e}"; continue
        if not row: continue
        if len(row) != len(columns): yield start, None, f"columns: {len(row)} instead of {len(columns)}"
        elif any("\ufffd" in c for c in row): yield start, None, "encoding"
        else: yield start, dict(zip(columns, row)), None


SLOW = re.compile(r"^(\w+\s?)*$")                           # a repeat inside a repeat
FAST = re.compile(r"^\w+(?:\s\w+)*\s?$")                    # every character has one possible role


def seconds(pattern, text):
    t = time.perf_counter(); pattern.match(text); return time.perf_counter() - t


SAMPLES = [("1,234.50", "."), ("(45.00)", "."), ("-12.30", "."), ("1.234,50", ","), ("1e3", "."), ("NaN", "."), ("12,50", ".")]


def main():
    def attempt(f, *a):
        try: return str(f(*a))
        except (ValueError, InvalidOperation) as e: return "rejected" if "amount_format" in str(e) else type(e).__name__
    rows = [[t, "comma" if m == "," else "point", attempt(wrong_amount, t), attempt(parse_amount, t, m)] for t, m in SAMPLES]
    regex = [[n, f"{seconds(SLOW, 'a' * n + '!'):.4f}", f"{seconds(FAST, 'a' * n + '!'):.6f}"] for n in (16, 20, 24)]
    out = Path(__file__).parents[2] / "evidence" / "PY-06"; out.mkdir(exist_ok=True)
    (out / "tables.json").write_text(json.dumps({"environment": {"classification": "EXECUTED"},
        "PY-06:amounts": {"cols": ["text", "decimal mark", "keep digits and points", "parse_amount"], "rows": rows},
        "PY-06:regex": {"cols": ["letters before the !", "nested repeat (s)", "one role per character (s)"], "rows": regex}}, indent=1) + "\n")
    print(*rows, *regex, sep="\n")


if __name__ == "__main__": main()
