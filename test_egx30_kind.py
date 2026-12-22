#!/usr/bin/env python3
"""test_egx30_kind.py: the index level's per-entry as_of and kind, on the mixed case the 21 December file actually showed.

On 21 December 2026 egx30_level.json carried EGX30 with scanner_update_time 1797855300 (14:15 Cairo) beside EGX70EWI and
EGX100EWI at 1797856200 (14:30 Cairo). The file said nothing about the difference, so a reader could not tell that EGX30's
level was a mid-session tick while the other two were closes. The writer now stamps every entry with as_of (the scanner's
own tick, Cairo time) and kind ('close' at or after 14:30, 'live' inside the session), and this test builds that exact
case rather than a made-up one.
"""
import importlib.util, os, sys, unittest
from datetime import timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'scripts'))
spec = importlib.util.spec_from_file_location('egx30_level', os.path.join(HERE, 'scripts', 'egx30_level.py'))
lvl = importlib.util.module_from_spec(spec); spec.loader.exec_module(lvl)
CAIRO = __import__('zoneinfo').ZoneInfo('Africa/Cairo')
MODE = 'delayed_streaming_900'


def row(close, tick, mode=MODE, last_bar=None):
    return [close, 0.22, 50303.1, 50519.5, 50216.9, 0, mode, tick, last_bar]


class KindRule(unittest.TestCase):
    def test_the_21_december_mixed_case(self):
        e30 = lvl.level_entry(row(50414.0, 1797855300), 1797857007, CAIRO)
        e70 = lvl.level_entry(row(16302.4, 1797856200), 1797857007, CAIRO)
        self.assertEqual(e30['date'], '2026-12-21')
        self.assertEqual(e30['as_of'], '2026-12-21T14:15:00+02:00')
        self.assertEqual(e30['kind'], 'live')
        self.assertEqual(e70['as_of'], '2026-12-21T14:30:00+02:00')
        self.assertEqual(e70['kind'], 'close')
        self.assertNotEqual(e30['kind'], e70['kind'])

    def test_the_boundary_is_the_close_itself(self):
        at = lvl.level_entry(row(100.0, 1797856200), 1797857007, CAIRO)
        before = lvl.level_entry(row(100.0, 1797856199), 1797857007, CAIRO)
        self.assertEqual(at['kind'], 'close')
        self.assertEqual(before['kind'], 'live')

    def test_a_row_inside_the_session_is_live(self):
        e = lvl.level_entry(row(100.0, 1797851700), 1797857007, CAIRO)   # 13:15 Cairo
        self.assertEqual(e['kind'], 'live')

    def test_an_unusable_row_is_none_not_a_guess(self):
        self.assertIsNone(lvl.level_entry(row(100.0, 1797856200, mode='delayed_streaming_1800'), 1797857007, CAIRO))
        self.assertIsNone(lvl.level_entry(row(0, 1797856200), 1797857007, CAIRO))
        self.assertIsNone(lvl.level_entry([100.0, 0, 0, 0, 0, 0, MODE, None], 1797857007, CAIRO))

    def test_kind_never_reads_the_level_change_time(self):
        # ut is our read time; two entries read at the same moment but ticked at different times must differ in kind.
        a = lvl.level_entry(row(100.0, 1797855300), 1797857007, CAIRO)
        b = lvl.level_entry(row(100.0, 1797856200), 1797857007, CAIRO)
        self.assertEqual(a['ut'], b['ut'])
        self.assertEqual([a['kind'], b['kind']], ['live', 'close'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
