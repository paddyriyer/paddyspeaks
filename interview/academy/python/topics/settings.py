"""PY-13: settings that fail at the start, not at 3 a.m., and secrets that don't end up in the log."""
from dataclasses import dataclass, field, fields
from evidence import write


class Secret:
    """Shows itself only when asked. repr, str and f-strings give stars."""
    __slots__ = ("_v",)
    def __init__(self, v): self._v = v
    def reveal(self): return self._v
    def __repr__(self): return "Secret(***)"
    __str__ = __repr__


def flag(text):
    try: return {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}[text.strip().lower()]
    except KeyError: raise ValueError(f"{text!r} is not true or false") from None


PARSE = {"db_url": str, "db_password": Secret, "batch_size": int, "dry_run": flag}


@dataclass(frozen=True)
class Settings:
    db_url: str
    db_password: Secret
    batch_size: int = 500
    dry_run: bool = True                    # the safe value is the default
    sources: dict = field(default_factory=dict, compare=False)

    @classmethod
    def load(cls, file, env, prefix="JOB_"):
        """Environment beats file, file beats default. All problems are reported together."""
        got, source, errors = {}, {}, []
        for name in PARSE:
            key = prefix + name.upper(); raw, where = (env[key], "environment") if key in env else (file[name], "file") if name in file else (None, "default")
            if raw is None: source[name] = where; continue
            try: got[name] = PARSE[name](str(raw)); source[name] = where
            except ValueError as e: errors.append(f"{name} from {where}: {e}")
        errors += [f"{f.name} is missing" for f in fields(cls) if f.name in ("db_url", "db_password") and f.name not in got and not any(e.startswith(f.name) for e in errors)]
        errors += [f"unknown setting {k}" for k in file.keys() - PARSE.keys()] + [f"unknown setting {k}" for k in env if k.startswith(prefix) and k[len(prefix):].lower() not in PARSE]
        if got.get("batch_size", 1) < 1: errors.append("batch_size must be at least 1")
        if errors: raise ValueError("; ".join(sorted(errors)))
        return cls(**got, sources=source)


def main():
    s = Settings.load({"db_url": "db.internal/shop", "batch_size": 1000}, {"JOB_DB_PASSWORD": "example-only", "JOB_DRY_RUN": "False"})
    try: Settings.load({"batchsize": 10}, {"JOB_DRY_RUN": "flase"}); err = ""
    except ValueError as e: err = str(e)
    write("PY-13", traps=(["code", "result"], [["bool('False')", str(bool("False"))], ["flag('False')", str(flag("False"))], ["printing the settings", str(s.db_password)]]),
          sources=(["setting", "value", "comes from"], [[k, str(getattr(s, k)), s.sources[k]] for k in PARSE]), errors=(["start with three mistakes"], [[e] for e in err.split("; ")]))


if __name__ == "__main__": main()
