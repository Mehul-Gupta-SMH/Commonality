# Contributing

Thanks for helping. Commonality is small and the rules are strict about being checkable, so a short issue or a small
pull request is the easiest way in.

## Before you start

- Look at the [open issues](https://github.com/Mehul-Gupta-SMH/Commonality/issues), especially the
  [roadmap (#13)](https://github.com/Mehul-Gupta-SMH/Commonality/issues/13). For a change in behaviour, open or comment
  on an issue first so we agree on the intent.
- Security problems: see [SECURITY.md](SECURITY.md). Do not open a public issue for an unfixed vulnerability.

## Set up and test

Python 3.11 or newer. The core uses the standard library only; please do not add a runtime dependency. The one optional extra is `sql` (sqlglot, for the SQL parser checks): install it with `pip install sqlglot` to run all the tests, which skip the parser tests without it. CI runs with it.

```bash
git clone https://github.com/Mehul-Gupta-SMH/Commonality && cd Commonality
python -m unittest discover -s tests        # the unit tests CI runs on 3.11, 3.12 and 3.13
python -m unittest eval.test_eval           # eval harness tests; four need /tmp/cvenv (see eval/README.md) and skip without it
python -m commonality check --base origin/main   # the same check CI runs on a pull request
```

Do not run `commonality init` in this repository's working tree: it would install hooks and skills into your checkout.
The eval harness runs it only in throwaway repositories.

## What a change needs

- **Tests.** A change in behaviour comes with a test that fails without it. A rule needs a case it refuses and a case it
  passes.
- **The lock.** `.commonality.lock` hashes the built-in rules, skills and overlay. If you change anything under
  `commonality/rules/` or `commonality/skills/`, the `check` job fails until the lock is refreshed. Refresh it without
  running `init`:

  ```bash
  python -c "from pathlib import Path; from commonality import core; r = Path('.'); (r / core.LOCK).write_text(core.lock_hash(r) + '\n')"
  ```

- **The README.** If you change what a hook, rule or command does, change the README in the same pull request, including
  the Limits section when the change adds or removes a limit.
- **Claims match data.** Eval results and README claims should not say more than the numbers support: give the count and
  the n, and say what was not run.

## Pull requests

Branch from `main`, keep the change focused, and describe it with a short Summary, any Limits, and a Test plan. CI must
pass (`test` on Python 3.11 to 3.13, and `check`). A maintainer reviews and merges.

## License

By contributing you agree that your contribution is licensed under the [Apache License 2.0](LICENSE), as the rest of the
project is.
