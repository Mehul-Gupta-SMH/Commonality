"""Load rules, check files, compute the lock hash. Stdlib only (needs Python 3.11+ for tomllib)."""
import codecs
import difflib
import hashlib
import re
import shutil
import tomllib
from . import ast_checks, sql_checks
from fnmatch import fnmatch
from dataclasses import dataclass
from pathlib import Path, PurePath

BUILTIN = Path(__file__).parent / "rules"
SKILLS = Path(__file__).parent / "skills"
SKILLS_DIR = ".claude/skills"  # where Claude Code reads a repo's skills
OVERLAY = "commonality.toml"
LOCK = ".commonality.lock"
WORK_ITEM = ".commonality/work-item.toml"


@dataclass
class Rule:
    id: str
    message: str
    applies_to: list
    severity: str = "block"  # "block" fails the check, "warn" only reports
    when: str = ""  # regex: the rule only applies to files matching it
    require: tuple = ()  # regexes that must all match
    forbid: tuple = ()  # regexes that must not match
    kinds: tuple = ()  # work-item kinds this rule applies to; empty = always
    python: str = ""  # optional AST matcher (see ast_checks.py); require/forbid are the fallback if the file does not parse
    calls: tuple = ()  # call-name globs the matcher looks for
    decorator: str = ""  # decorator glob, for the matcher that looks inside a decorated class
    sql: str = ""  # optional SQL matcher that needs sqlglot (see sql_checks.py); require/forbid still run after it
    tables: tuple = ()  # table-name globs the `sql` matcher looks at
    columns: tuple = ()  # column names the matched tables must have
    paths_from: str = ""  # name of a commonality.toml key that lists dbt model path globs for the `sql` matcher (off when the key is absent)
    model_paths: tuple = ()  # filled from that key: files matching one of these globs are dbt models (a bare SELECT) and are judged on their output columns
    strip_comments: bool = False  # SQL rules: ignore `--` and `/* */` comments, so a name in a comment satisfies or triggers nothing


def _overlay(root):
    f = Path(root) / OVERLAY
    return tomllib.loads(f.read_text()) if f.exists() else {}


def _rule_files(root):
    files = sorted(BUILTIN.glob("*.toml"))
    team = _overlay(root).get("rules_dir")
    if team:
        files += sorted((Path(root) / team).glob("*.toml"))
    return files


def load_rules(root):
    rules = {}
    for f in _rule_files(root):
        d = tomllib.loads(f.read_text())
        for k in ("id", "message", "applies_to"):
            if k not in d:
                raise ValueError(f"{f.name}: missing '{k}'")
        if not (d.get("require") or d.get("forbid") or d.get("python")):
            raise ValueError(f"{f.name}: needs 'require' or 'forbid'")
        if d.get("python") and d["python"] not in ast_checks.MATCHERS:
            raise ValueError(f"{f.name}: unknown python matcher '{d['python']}' (known: {', '.join(ast_checks.MATCHERS)})")
        if d.get("python") and not d.get("calls"):
            raise ValueError(f"{f.name}: a 'python' matcher needs 'calls'")
        if d.get("python") == "call-in-decorated-class" and not d.get("decorator"):
            raise ValueError(f"{f.name}: 'call-in-decorated-class' needs 'decorator'")
        if d.get("sql") and d["sql"] not in sql_checks.MATCHERS:
            raise ValueError(f"{f.name}: unknown sql matcher '{d['sql']}' (known: {', '.join(sql_checks.MATCHERS)})")
        if d.get("sql") and not (d.get("tables") and d.get("columns")):
            raise ValueError(f"{f.name}: a 'sql' matcher needs 'tables' and 'columns'")
        if d.get("severity", "block") not in ("block", "warn"):
            raise ValueError(f"{f.name}: severity must be 'block' or 'warn'")
        rules[d["id"]] = Rule(**{**d, **{k: tuple(d.get(k, ())) for k in ("require", "forbid", "kinds", "calls", "tables", "columns")}})  # a team rule with the same id replaces the built-in
    for r in rules.values():
        if r.paths_from:
            globs = _overlay(root).get(r.paths_from, [])
            if not isinstance(globs, list) or not all(isinstance(g, str) for g in globs):
                raise ValueError(f"{OVERLAY}: {r.paths_from} must be a list of path globs")
            r.model_paths = tuple(globs) or r.model_paths
    for d in _overlay(root).get("disable", []):
        if not d.get("reason", "").strip():
            raise ValueError(f"{OVERLAY}: disabling '{d.get('id')}' needs a reason")
        if d["id"] not in rules:
            raise ValueError(f"{OVERLAY}: unknown rule '{d['id']}'")
        del rules[d["id"]]
    return list(rules.values())


def lock_hash(root):
    h = hashlib.sha256()
    ov = Path(root) / OVERLAY
    for f in _rule_files(root) + ([ov] if ov.exists() else []):
        h.update(f.name.encode() + f.read_bytes())
    for name, (path, _) in sorted(skill_sources(root).items()):
        for f in sorted(p for p in path.rglob("*") if p.is_file()):
            h.update(name.encode() + str(f.relative_to(path)).encode() + f.read_bytes())
    h.update((SKILLS / "skills.toml").read_bytes())
    return h.hexdigest()


def lock_problem(root):
    """None if the committed lock matches the current rules, else why not."""
    lock = Path(root) / LOCK
    if not lock.exists():
        return f"{LOCK} missing: run `commonality init`"
    if lock.read_text().strip() != lock_hash(root):
        return f"{LOCK} is stale (rules or skills changed): run `commonality init`"
    return skills_problem(root)


def skill_kinds_builtin():
    return tomllib.loads((SKILLS / "skills.toml").read_text())


def check_skill(path):
    """A skill is a folder whose SKILL.md names it after the folder and says when to use it."""
    front = Path(path, "SKILL.md").read_text().split("---")[1]
    if not re.search(rf'(?m)^name:\s*"?{re.escape(Path(path).name)}"?\s*$', front):
        raise ValueError(f"{path}/SKILL.md: 'name' must be '{Path(path).name}'")
    if not re.search(r"(?m)^description:\s*\S", front):
        raise ValueError(f"{path}/SKILL.md: needs a 'description' saying when to use it")


def skill_sources(root):
    """name -> (folder, kinds). Built-ins first; skills in the overlay's skills_dir are added (same name
    replaces a built-in); the overlay's [skills] table sets which work-item kinds install each one.
    kinds == [] means always."""
    src = {n: (SKILLS / n, k) for n, k in skill_kinds_builtin().items()}
    ov = _overlay(root)
    if d := ov.get("skills_dir"):
        for f in sorted((Path(root) / d).glob("*/SKILL.md")):
            check_skill(f.parent)
            src[f.parent.name] = (f.parent, [])
    for name, kinds in ov.get("skills", {}).items():
        if name not in src:
            raise ValueError(f"{OVERLAY}: [skills] names unknown skill '{name}'")
        src[name] = (src[name][0], list(kinds))
    for name in disabled_skills(root):
        if name not in src:
            raise ValueError(f"{OVERLAY}: [[disable_skill]] names unknown skill '{name}'")
        del src[name]
    return src


def disabled_skills(root):
    """Skill names the overlay turns off. Like [[disable]] for rules, each needs a written reason."""
    names = []
    for d in _overlay(root).get("disable_skill", []):
        if not d.get("reason", "").strip():
            raise ValueError(f"{OVERLAY}: disabling skill '{d.get('id')}' needs a reason")
        names.append(d.get("id"))
    return names


def wanted_skills(root, kind):
    return [n for n, (_, kinds) in skill_sources(root).items() if not kinds or kind in kinds]


def install_skills(root, kind):
    """Copy the skills wanted for `kind` into the repo; remove our other skills. Others are left alone."""
    want = wanted_skills(root, kind)
    for name in disabled_skills(root):  # a skill installed before it was disabled must go
        shutil.rmtree(Path(root) / SKILLS_DIR / name, ignore_errors=True)
    for name, (path, _) in skill_sources(root).items():
        dest = Path(root) / SKILLS_DIR / name
        if dest.resolve() == path.resolve():
            raise ValueError(f"{OVERLAY}: skills_dir must not be {SKILLS_DIR}; installed copies live there")
        shutil.rmtree(dest, ignore_errors=True)
        if name in want:
            shutil.copytree(path, dest)


def skills_problem(root):
    """None if every wanted skill is installed unmodified, else why not."""
    item = load_work_item(root)
    sources = skill_sources(root)
    for name in wanted_skills(root, item and item["kind"]):
        path = sources[name][0]
        for src in sorted(path.rglob("*")):
            dst = Path(root) / SKILLS_DIR / name / src.relative_to(path)
            if src.is_file() and (not dst.exists() or dst.read_bytes() != src.read_bytes()):
                return f"skill '{name}' is missing or modified in {SKILLS_DIR}: run `commonality init`"
    return None


def known_kinds(root):
    """Kinds some rule or skill names, plus any the overlay declares with kinds = [...]."""
    kinds = set(_overlay(root).get("kinds", []))
    kinds.update(k for r in load_rules(root) for k in r.kinds)
    kinds.update(k for _, ks in skill_sources(root).values() for k in ks)
    return kinds


def strict_kinds(root):
    """strict_kinds = true in the overlay turns an unknown work-item kind from a warning into an error."""
    return bool(_overlay(root).get("strict_kinds", False))


def kind_problem(root, kind):
    """None if `kind` is known, else a message (with the closest known kind when there is one)."""
    known = known_kinds(root)
    if not kind or kind in known:
        return None
    near = difflib.get_close_matches(kind, sorted(known), n=1)
    hint = f"; did you mean '{near[0]}'?" if near else ""
    return (f"work item kind '{kind}' matches no rule or skill, so only the always-on ones apply{hint} "
            f"(known: {', '.join(sorted(known))}; declare a custom kind with kinds = [...] in {OVERLAY})")


def parse_work_item(text, name="work item"):
    """A work item is TOML: id, kind (selects rules), optional scope (path globs), notes."""
    d = tomllib.loads(text)
    for k in ("id", "kind"):
        if not str(d.get(k, "")).strip():
            raise ValueError(f"{name}: needs '{k}'")
    return d


def read_work_item(f):
    return parse_work_item(Path(f).read_text(), Path(f).name)


def load_work_item(root):
    """The active work item, or None."""
    f = Path(root) / WORK_ITEM
    return read_work_item(f) if f.exists() else None


def scope_problem(item, path):
    """None if `path` (relative to the repo) is inside the item's scope, else why not."""
    scope = (item or {}).get("scope")
    if scope and not any(fnmatch(path, g) for g in scope):
        return f"{path} is outside the scope of work item {item['id']} ({', '.join(scope)})"
    return None


def strip_sql_comments(text):
    """Drop `-- ...` and `/* ... */` comments. String literals and quoted names ('..', "..", `..`) are kept as they are,
    so a `--` inside a literal does not eat the rest of the line. Newlines stay."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "'\"`":
            j = i + 1
            while j < n:
                if text[j] == c:
                    if j + 1 < n and text[j + 1] == c:  # a doubled quote is an escaped quote
                        j += 2
                        continue
                    break
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        else:
            out.append(c)
            i += 1
    return "".join(out)


def decode(data):
    """Bytes of a checked file as text. It never gives up, so a file cannot be left unchecked by its encoding: UTF-16
    and UTF-32 are read by their byte-order mark, anything else as UTF-8 with U+FFFD for the bytes that are not, and NUL
    characters are dropped (which leaves the ASCII of UTF-16 without a mark readable)."""
    boms = ((codecs.BOM_UTF32_LE, "utf-32"), (codecs.BOM_UTF32_BE, "utf-32"),  # before UTF-16: its mark is a prefix
            (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16"))
    encoding = next((e for bom, e in boms if data.startswith(bom)), "utf-8")
    return data.decode(encoding, "replace").replace("\0", "").replace("\r\n", "\n").replace("\r", "\n")


def read_source(path):
    return decode(Path(path).read_bytes())


def matches(path, globs):
    """True when `path` matches one of `globs`, also with its extension lower-cased (`DIM.SQL` is a `*.sql` file)."""
    suffix = PurePath(path).suffix
    lower = path[:len(path) - len(suffix)] + suffix.lower()
    return any(PurePath(p).match(g) for p in (path, lower) for g in globs)


def is_model(rule, path):
    """True when `path` matches one of the rule's dbt model globs (see `dimension_models` in the README)."""
    return matches(path, rule.model_paths)


def unjudged_models(rules, path, text):
    """(rule, reason) for each dbt-model rule that matches `path` but could not judge it (no sqlglot, a SELECT *, a macro)."""
    for r in rules:
        if r.sql and matches(path, r.applies_to) and is_model(r, path):
            reason = sql_checks.run_model(r, text)[1]
            if reason:
                yield r, reason


def check_text(rules, path, text, kind=None):
    """Yield (rule, detail) for each violation of `text` as file `path`, under work-item `kind`."""
    for r in rules:
        if r.kinds and kind not in r.kinds:
            continue
        if not matches(path, r.applies_to):
            continue
        if r.sql and is_model(r, path):  # a dbt model has no CREATE TABLE: it is judged on its select list, not by `when`
            for h in sql_checks.run_model(r, text)[0] or ():
                yield r, h
            continue
        body = strip_sql_comments(text) if r.strip_comments else text  # per rule: other rules see the file as written
        if r.when and not re.search(r.when, body):
            continue
        if r.sql and not (any(not re.search(p, body) for p in r.require) or any(re.search(p, body) for p in r.forbid)):
            # the regexes found nothing: the parser may still find a table they could not judge. It never replaces them
            # (they run below), and it stays quiet when they already fire, so one bad table is one finding.
            for h in sql_checks.run(r, body) or ():
                yield r, h
        if r.python and (hits := ast_checks.run(r, body)) is not None:
            for h in hits:
                yield r, h
            continue
        if missing := [p for p in r.require if not re.search(p, body)]:
            yield r, f"{len(missing)} of {len(r.require)} required patterns missing"
        if any(re.search(p, body) for p in r.forbid):
            yield r, "forbidden pattern found"
