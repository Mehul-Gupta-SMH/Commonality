import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from commonality import cli, core

BAD_DIM = "CREATE TABLE dim_customer (id INT, name TEXT);"
GOOD_DIM = "CREATE TABLE dim_customer (id INT, effective_from DATE, effective_to DATE, is_current BOOL);"
LOOP = "for t in texts:\n    r = client.chat.completions.create(model='m', messages=t)\n"
BATCH = "client.batches.create(input_file_id=f)\n"


BACKFILL = "INSERT INTO fact_sales SELECT * FROM staging;"
SAFE_BACKFILL = "DELETE FROM fact_sales WHERE d = '2026-01-01'; " + BACKFILL


def violations(path, text, root=".", kind=None):
    return {r.id for r, _ in core.check_text(core.load_rules(root), path, text, kind)}


class RuleTests(unittest.TestCase):
    def test_scd2(self):
        self.assertEqual(violations("a.sql", BAD_DIM), {"data.scd2-dimensions"})
        self.assertEqual(violations("a.sql", GOOD_DIM), set())
        self.assertEqual(violations("a.sql", "CREATE TABLE fact_sales (id INT);"), set())

    def test_llm_loop_and_persistence(self):
        self.assertEqual(violations("a.py", LOOP), {"llm.batch-not-loop", "llm.persist-results"})
        self.assertEqual(violations("a.py", LOOP + "db.commit()\n"), {"llm.batch-not-loop"})
        self.assertEqual(violations("a.py", BATCH), set())
        # a call after the loop is not in the loop
        self.assertNotIn("llm.batch-not-loop",
                         violations("a.py", "for x in y:\n    pass\nclient.messages.create(m=1)\n"))


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def run_in(self, fn, *a):
        with mock.patch("pathlib.Path.cwd", return_value=self.root):
            return fn(*a)

    def test_overlay_disable_needs_reason(self):
        (self.root / "commonality.toml").write_text('[[disable]]\nid = "data.scd2-dimensions"\n')
        with self.assertRaises(ValueError):
            core.load_rules(self.root)
        (self.root / "commonality.toml").write_text(
            '[[disable]]\nid = "data.scd2-dimensions"\nreason = "type 1 by design"\n')
        self.assertEqual(violations("a.sql", BAD_DIM, self.root), set())

    def test_overlay_unknown_id_is_an_error(self):
        (self.root / "commonality.toml").write_text('[[disable]]\nid = "nope"\nreason = "x"\n')
        with self.assertRaises(ValueError):
            core.load_rules(self.root)

    def test_team_rule_dir(self):
        (self.root / "team").mkdir()
        (self.root / "team" / "no-print.toml").write_text(
            'id = "team.no-print"\napplies_to = ["*.py"]\nmessage = "no print"\nforbid = ["print\\\\("]\n')
        (self.root / "commonality.toml").write_text('rules_dir = "team"\n')
        self.assertEqual(violations("a.py", "print(1)", self.root), {"team.no-print"})

    def test_init_lock_and_staleness(self):
        self.assertIn("missing", core.lock_problem(self.root))
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_init)
        self.assertIsNone(core.lock_problem(self.root))
        settings = json.loads((self.root / ".claude" / "settings.json").read_text())
        self.assertEqual(set(settings["hooks"]), {"PreToolUse", "PostToolUse"})
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_init)  # idempotent: hooks are not duplicated
        settings = json.loads((self.root / ".claude" / "settings.json").read_text())
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 1)
        (self.root / "commonality.toml").write_text("")
        self.assertIn("stale", core.lock_problem(self.root))

    def item(self, body):
        (self.root / ".commonality").mkdir(exist_ok=True)
        (self.root / core.WORK_ITEM).write_text(body)

    def test_kind_gated_rule_applies_only_to_matching_work_item(self):
        self.assertEqual(violations("a.sql", BACKFILL), set())
        self.assertEqual(violations("a.sql", BACKFILL, kind="feature"), set())
        self.assertEqual(violations("a.sql", BACKFILL, kind="backfill"), {"data.backfill-idempotent"})
        self.assertEqual(violations("a.sql", SAFE_BACKFILL, kind="backfill"), set())
        self.assertIn("data.scd2-dimensions", violations("a.sql", BAD_DIM, kind="backfill"))  # baseline still on

    def test_work_item_needs_id_and_kind(self):
        self.item('id = "DE-1"\n')
        with self.assertRaises(ValueError):
            core.load_work_item(self.root)
        self.assertIsNone(core.load_work_item(self.tmp.name + "/nowhere"))

    def test_work_command_activates_shows_and_clears(self):
        src = self.root / "DE-7.toml"
        src.write_text('id = "DE-7"\nkind = "backfill"\nscope = ["warehouse/*"]\n')
        with redirect_stdout(io.StringIO()) as out:
            self.run_in(cli.cmd_work, [str(src)])
            self.run_in(cli.cmd_work, [])
        self.assertIn("kind=backfill", out.getvalue())
        self.assertEqual(core.load_work_item(self.root)["id"], "DE-7")
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_work, ["--clear"])
        self.assertIsNone(core.load_work_item(self.root))

    def test_check_applies_active_work_item_kind(self):
        (self.root / "a.sql").write_text(BACKFILL)
        self.item('id = "DE-7"\nkind = "backfill"\n')
        with redirect_stdout(io.StringIO()) as out:
            self.run_in(cli.cmd_init)
            self.run_in(cli.cmd_check, ["a.sql"])
        self.assertIn("data.backfill-idempotent", out.getvalue())

    def test_scope_blocks_edits_outside_the_work_item(self):
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_init)
        self.item('id = "DE-7"\nkind = "backfill"\nscope = ["warehouse/*"]\n')
        pre = {"hook_event_name": "PreToolUse", "tool_name": "Write"}
        inside = {**pre, "tool_input": {"file_path": str(self.root / "warehouse/sql/a.sql")}}
        outside = {**pre, "tool_input": {"file_path": str(self.root / "app/main.py")}}
        self.assertEqual(self.hook(inside)[0], 0)
        code, msg = self.hook(outside)
        self.assertEqual(code, 2)
        self.assertIn("DE-7", msg)

    def hook(self, payload):
        err = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"cwd": str(self.root), **payload}))), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            return cli.cmd_hook(), err.getvalue()

    def test_gate_blocks_edits_until_init_but_not_other_tools(self):
        edit = {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": "a.py"}}
        code, msg = self.hook(edit)
        self.assertEqual(code, 2)
        self.assertIn("commonality init", msg)
        self.assertEqual(self.hook({**edit, "tool_name": "Bash"})[0], 0)
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_init)
        self.assertEqual(self.hook(edit)[0], 0)

    def test_post_edit_blocks_on_block_severity(self):
        (self.root / "a.sql").write_text(BAD_DIM)
        code, msg = self.hook({"hook_event_name": "PostToolUse", "tool_name": "Write",
                               "tool_input": {"file_path": "a.sql"}})
        self.assertEqual(code, 2)
        self.assertIn("data.scd2-dimensions", msg)

    def test_post_edit_parses_apply_patch(self):
        (self.root / "a.sql").write_text(BAD_DIM)
        patch = "*** Begin Patch\n*** Update File: a.sql\n@@\n*** End Patch"
        code, _ = self.hook({"hook_event_name": "PostToolUse", "tool_name": "apply_patch",
                             "tool_input": {"command": patch}})
        self.assertEqual(code, 2)

    def test_check_command_exit_codes(self):
        (self.root / "a.sql").write_text(GOOD_DIM)
        with redirect_stdout(io.StringIO()):
            self.run_in(cli.cmd_init)
            self.assertEqual(self.run_in(cli.cmd_check, ["a.sql"]), 0)
            (self.root / "a.sql").write_text(BAD_DIM)
            self.assertEqual(self.run_in(cli.cmd_check, ["a.sql"]), 1)


if __name__ == "__main__":
    unittest.main()
