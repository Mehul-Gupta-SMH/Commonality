"""Optional SQL matchers for rules (`sql = "<name>"`). They need sqlglot, which is not a dependency of the core:
`pip install commonality[sql]`. Without it a rule falls back to its regexes, and `commonality check` says so.

A matcher returns a list of findings, or None when it cannot say (sqlglot missing, or the text does not parse in any
dialect it tries, for example a dbt model with Jinja). It only ever adds findings: the regex `require` / `forbid` of the
rule still run, and the parser is only asked when they found nothing, so a parser that sees less than the regex never
weakens the rule and one bad table is reported once.
"""
import logging
from fnmatch import fnmatchcase

try:
    import sqlglot
    from sqlglot import exp
except ImportError:  # the core stays stdlib-only
    sqlglot = exp = None

DIALECTS = (None, "bigquery", "tsql", "snowflake", "postgres", "mysql", "duckdb", "spark")


def available():
    return sqlglot is not None


def _parse(text):
    """The statements of `text` in the first dialect that reads them best, or None. sqlglot does not raise on syntax it cannot
    read in the dialect it was given: it returns a generic Command and logs a warning. So count the Commands per dialect and
    keep the dialect with the fewest; a statement left as a Command is simply not judged here (the regexes still cover it)."""
    log = logging.getLogger("sqlglot")
    level, log.level = log.level, logging.CRITICAL  # the hook's stderr is read by the agent: keep sqlglot's warnings out of it
    best = None
    try:
        for dialect in DIALECTS:
            try:
                statements = [s for s in sqlglot.parse(text, read=dialect) if s is not None]
            except Exception:  # ParseError, TokenError: try the next dialect
                continue
            commands = sum(isinstance(s, exp.Command) for s in statements)
            if best is None or commands < best[0]:
                best = (commands, statements)
            if commands == 0:
                break
    finally:
        log.level = level
    return best[1] if best else None


def _columns(stmt):
    """Lower-case output column names of a CREATE TABLE statement, or None if they cannot be told
    (SELECT *, LIKE / CLONE, no column list)."""
    target = stmt.this
    if isinstance(target, exp.Schema):  # CREATE TABLE t (a INT, b INT)
        names = [c.name.lower() for c in target.expressions if isinstance(c, exp.ColumnDef)]
        return names or None
    query = stmt.expression  # CREATE TABLE t AS SELECT ...
    selects = getattr(query, "selects", None)
    if not selects:
        return None
    if any(isinstance(s, exp.Star) or (isinstance(s, exp.Column) and isinstance(s.this, exp.Star)) for s in selects):
        return None
    return [s.alias_or_name.lower() for s in selects if s.alias_or_name]


def _table_columns(rule, text):
    """`table-columns`: each CREATE TABLE whose name matches one of rule.tables must have every name in rule.columns
    among its columns (the column list, or the select list of a CTAS). One finding per offending statement."""
    statements = _parse(text)
    if statements is None:
        return None
    findings = []
    for stmt in statements:
        if not isinstance(stmt, exp.Create) or str(stmt.args.get("kind") or "").upper() != "TABLE":
            continue
        target = stmt.this.this if isinstance(stmt.this, exp.Schema) else stmt.this
        name = getattr(target, "name", "") or ""
        if not any(fnmatchcase(name.lower(), g.lower()) for g in rule.tables):
            continue
        have = _columns(stmt)
        if have is None:
            continue
        missing = [c for c in rule.columns if c.lower() not in have]
        if missing:
            findings.append(f"{name}: columns missing from the {'select list' if stmt.expression is not None else 'column list'}: {', '.join(missing)}")
    return findings


MATCHERS = {"table-columns": _table_columns}


def run(rule, text):
    """Findings for `rule.sql`, or None when sqlglot is missing or the text does not parse."""
    if sqlglot is None:
        return None
    return MATCHERS[rule.sql](rule, text)
