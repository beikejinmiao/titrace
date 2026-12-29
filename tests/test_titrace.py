import io
import unittest
from contextlib import redirect_stderr
from unittest.mock import Mock, patch

import titrace


class StartupTests(unittest.TestCase):
    def test_service_selection(self):
        white = ['ad_gfw', 'alexa', 'icp', 'tihub']
        cases = [
            (['blocklist'], ['blocklist']),
            (['whitelist'], white),
            (['all'], ['blocklist'] + white),
            ([], ['blocklist'] + white),
        ]
        for args, expected in cases:
            with self.subTest(args=args), patch('titrace.Process') as process:
                children = [Mock(exitcode=0) for _ in expected]
                process.side_effect = children
                titrace.main(args)
                self.assertCountEqual([c.kwargs['name'] for c in process.call_args_list], expected)
                for child in children:
                    child.start.assert_called_once_with()
                    child.join.assert_called_once_with()

    def test_unknown_service_does_not_run_anything(self):
        with patch('titrace.Process') as process, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                titrace.main(['unknown'])
            self.assertEqual(error.exception.code, 2)
            process.assert_not_called()

    def test_failed_process_exits_nonzero(self):
        with patch('titrace.Process') as process:
            process.return_value.exitcode = 1
            with self.assertRaises(SystemExit) as error:
                titrace.main(['blocklist'])
            self.assertEqual(error.exception.code, 1)
