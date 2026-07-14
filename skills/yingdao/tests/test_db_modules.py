import inspect
import unittest

from skills.yingdao import db_browser, db_cookie, db_element, db_file, db_network

PUBLIC_MODULES = (db_browser, db_cookie, db_element, db_file, db_network)


class YingdaoPublicModulesTest(unittest.TestCase):
    def test_public_function_signatures_have_no_annotations_or_defaults(self) -> None:
        for module in PUBLIC_MODULES:
            functions = inspect.getmembers(module, inspect.isfunction)
            for name, function in functions:
                if name.startswith("_") or function.__module__ != module.__name__:
                    continue
                with self.subTest(module=module.__name__, function=name):
                    signature = inspect.signature(function)
                    self.assertEqual(
                        signature.return_annotation,
                        inspect.Signature.empty,
                    )
                    for parameter in signature.parameters.values():
                        self.assertEqual(parameter.annotation, inspect.Parameter.empty)
                        self.assertEqual(parameter.default, inspect.Parameter.empty)

    def test_open_page_exposes_only_url_input(self) -> None:
        signature = inspect.signature(db_browser.open_page)
        self.assertEqual(list(signature.parameters), ["url"])

    def test_open_page_with_options_exposes_advanced_inputs(self) -> None:
        signature = inspect.signature(db_browser.open_page_with_options)
        self.assertEqual(
            list(signature.parameters),
            ["url", "chrome_path", "profile_path", "port", "command_line_args"],
        )

    def test_get_active_page_exposes_no_inputs(self) -> None:
        signature = inspect.signature(db_browser.get_active_page)
        self.assertEqual(list(signature.parameters), [])

    def test_runtime_modules_do_not_expose_dp_facades(self) -> None:
        for module in PUBLIC_MODULES:
            with self.subTest(module=module.__name__):
                self.assertFalse(
                    any(name.startswith("dp_") for name in vars(module)),
                )

    def test_private_implementations_keep_type_annotations(self) -> None:
        for module in PUBLIC_MODULES:
            functions = inspect.getmembers(module, inspect.isfunction)
            for name, function in functions:
                if not name.startswith("_") or function.__module__ != module.__name__:
                    continue
                with self.subTest(module=module.__name__, function=name):
                    signature = inspect.signature(function)
                    self.assertNotEqual(
                        signature.return_annotation,
                        inspect.Signature.empty,
                    )
                    for parameter in signature.parameters.values():
                        self.assertNotEqual(
                            parameter.annotation,
                            inspect.Parameter.empty,
                        )


if __name__ == "__main__":
    unittest.main()
