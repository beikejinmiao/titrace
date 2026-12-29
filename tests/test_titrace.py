import io
import unittest
from contextlib import redirect_stderr
from unittest.mock import Mock, patch

import titrace


class StartupTests(unittest.TestCase):
    @patch('modules.whitelist.summary.save_summary')
    def test_service_selection(self, save_summary):
        white = ['ad_gfw', 'alexa', 'icp', 'tihub']
        cases = [
            (['blocklist'], ['blocklist']),
            (['whitelist'], white),
            (['all'], ['blocklist'] + white),
            ([], ['blocklist'] + white),
        ]
        for args, expected in cases:
            with self.subTest(args=args), patch('titrace.Process') as process:
                save_summary.reset_mock()
                children = [Mock(exitcode=0) for _ in expected]
                process.side_effect = children
                titrace.main(args)
                self.assertCountEqual([c.kwargs['name'] for c in process.call_args_list], expected)
                for child in children:
                    child.start.assert_called_once_with()
                    child.join.assert_called_once_with()
                if args == ['blocklist']:
                    save_summary.assert_not_called()
                else:
                    save_summary.assert_called_once()
                    paths, day = save_summary.call_args.args
                    self.assertEqual([p.name for p in paths], [f'{m}.sources.{day}.csv' for m in white])

    @patch('modules.whitelist.summary.save_summary')
    def test_failed_whitelist_does_not_use_stale_sources(self, save_summary):
        with patch('titrace.Process', side_effect=[Mock(exitcode=n) for n in (0, 1, 0, 0)]):
            with self.assertRaises(SystemExit):
                titrace.main(['whitelist'])
        save_summary.assert_not_called()

    @patch('modules.whitelist.summary.save_summary')
    def test_failed_blocklist_does_not_prevent_whitelist_summary(self, save_summary):
        with patch('titrace.Process', side_effect=[Mock(exitcode=n) for n in (1, 0, 0, 0, 0)]):
            with self.assertRaises(SystemExit):
                titrace.main(['all'])
        save_summary.assert_called_once()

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
