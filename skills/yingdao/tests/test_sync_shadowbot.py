import ast
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from skills.yingdao.scripts import sync_shadowbot


class ShadowBotRuntimeRenderTest(unittest.TestCase):
    def test_all_runtime_modules_compile_with_official_header(self) -> None:
        for module_name in sync_shadowbot.RUNTIME_MODULE_NAMES:
            with self.subTest(module=module_name):
                source_path = sync_shadowbot.SOURCE_ROOT / module_name
                source = source_path.read_text(encoding="utf-8")

                rendered = sync_shadowbot.render_runtime_module(source)
                tree = ast.parse(rendered)
                source_tree = ast.parse(source)
                function_names = {
                    node.name for node in tree.body if isinstance(node, ast.FunctionDef)
                }
                source_public_functions = {
                    node.name
                    for node in source_tree.body
                    if isinstance(node, ast.FunctionDef)
                    and not node.name.startswith("_")
                }

                compile(rendered, module_name, "exec")
                self.assertNotIn(sync_shadowbot.FUTURE_IMPORT, rendered)
                self.assertIn("main", function_names)
                self.assertTrue(source_public_functions.issubset(function_names))
                self.assertIn("from . import package", rendered)
                self.assertIn("from .package import variables as glv", rendered)

    def test_runtime_main_matches_shadowbot_signature(self) -> None:
        source = sync_shadowbot.render_runtime_module(
            "def operation(value):\n    return value\n"
        )
        tree = ast.parse(source)
        main_node = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )

        self.assertEqual([argument.arg for argument in main_node.args.args], ["args"])
        self.assertIsNone(main_node.returns)
        self.assertEqual(main_node.args.defaults, [])


class ShadowBotSynchronizeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.target = Path(r"C:\ShadowBot\app\xbot_robot")
        self.change = sync_shadowbot.RuntimeChange(
            name="db_browser.py",
            target_path=self.target / "db_browser.py",
            content="runtime source\n",
            status="different",
        )

    @patch.object(sync_shadowbot, "collect_changes")
    @patch.object(sync_shadowbot, "validate_target_path")
    @patch.object(sync_shadowbot, "_write_runtime_module")
    def test_default_mode_only_reports_changes(
        self,
        write_module: Mock,
        validate_target: Mock,
        collect_changes: Mock,
    ) -> None:
        collect_changes.return_value = [self.change]

        result = sync_shadowbot.synchronize(self.target, False, False)

        self.assertEqual(result, [self.change])
        validate_target.assert_called_once_with(self.target)
        write_module.assert_not_called()

    @patch.object(sync_shadowbot, "collect_changes")
    @patch.object(sync_shadowbot, "validate_target_path")
    @patch.object(sync_shadowbot, "_write_runtime_module")
    def test_apply_requires_studio_closed_confirmation(
        self,
        write_module: Mock,
        validate_target: Mock,
        collect_changes: Mock,
    ) -> None:
        collect_changes.return_value = [self.change]

        with self.assertRaisesRegex(RuntimeError, "ShadowBot Studio"):
            sync_shadowbot.synchronize(self.target, True, False)

        validate_target.assert_called_once_with(self.target)
        write_module.assert_not_called()

    @patch.object(sync_shadowbot, "collect_changes")
    @patch.object(sync_shadowbot, "validate_target_path")
    @patch.object(sync_shadowbot, "_write_runtime_module")
    def test_apply_writes_only_pending_runtime_modules(
        self,
        write_module: Mock,
        validate_target: Mock,
        collect_changes: Mock,
    ) -> None:
        current = sync_shadowbot.RuntimeChange(
            name="db_element.py",
            target_path=self.target / "db_element.py",
            content="current source\n",
            status="current",
        )
        collect_changes.return_value = [self.change, current]

        sync_shadowbot.synchronize(self.target, True, True)

        validate_target.assert_called_once_with(self.target)
        write_module.assert_called_once_with(self.change)


if __name__ == "__main__":
    unittest.main()
