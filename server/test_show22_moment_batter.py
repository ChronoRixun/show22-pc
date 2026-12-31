"""Check the per-game controls sent to both Show 22 Moment entry points."""

from contextvars import Context
import json
import unittest
import xml.etree.ElementTree as ET

import olserver


class MomentBatterLock(unittest.TestCase):
    def test_only_featured_home_runs_lock_the_leadoff_slot(self):
        home_runs = {522211, 522310, 522313}
        all_ids = home_runs | {522210, 522311, 522312, 522314}
        for method, query in (
            ('view_missions_by_ids', {'moment_ids': ','.join(map(str, sorted(all_ids)))}),
            ('view_missions', {'set_ids': '522201,522202,522301'}),
        ):
            reply, _ = Context().run(olserver.program_moment_reply,
                                     'singles_mission.' + method, json.dumps(query))
            rows = ET.fromstring(reply).findall('.//SinglesMission')
            self.assertEqual({int(row.get('Id')) for row in rows}, all_ids)
            for row in rows:
                mid = int(row.get('Id'))
                with self.subTest(method=method, moment=mid):
                    option, = json.loads(row.get('PerGameOptions'))['OptionsList']
                    team = option['UsersTeamData']
                    self.assertIs(team['allowLineupEditing'], False)
                    if mid not in home_runs:
                        self.assertFalse(team.get('isPlayerLock'))
                        self.assertNotIn('Player', team)
                        self.assertNotIn('PlayerLocation', team)
                        continue
                    self.assertIs(team.get('isPlayerLock'), True)
                    self.assertEqual(team['PlayerLocation'], 0)
                    self.assertEqual(team['Player'], 0)
                    self.assertEqual(option['StartingSituationData']['userCurrentBatter'], team['Player'])
                    self.assertEqual(option['DurationData'], {'Type': 'outs', 'Value': 3})
                    self.assertFalse(team['isFieldingOn'])
                    self.assertFalse(team['isBaserunningOn'])
                    start = option['StartingSituationData']
                    self.assertEqual(start['cpuCurrentPitcher'], 0)
                    self.assertIs(start['cpuCurrentPitcherIsStarter'], True)
                    self.assertEqual(option['OpponentTeamData']['TeamId'], 7 if mid == 522313 else 1)
                    self.assertIn('before he makes 3 outs', row.get('Description'))
                    goal, = json.loads(row.get('WinningCriteriaDetail'))['stat_conditions']
                    self.assertEqual((goal['field'], goal['value']), ('HR', 1))
                    self.assertEqual(json.loads(row.get('LosingCriteriaDetail'))['stat_conditions'], [])

    def test_first_inning_only_for_the_three_homers(self):
        ids = '522210,522211,522310,522311,522312,522313,522314'
        for route in ('singles_mission.', 'arena_tutorial.singles_mission.'):
            reply, _ = Context().run(olserver.program_moment_reply, route + 'view_situations',
                                     json.dumps({'situation_ids': ids}))
            rows = ET.fromstring(reply).findall('.//Situation')
            self.assertEqual(len(rows), 7)
            for row in rows:
                mid = int(row.get('id'))
                start = json.loads(row.get('data'))
                with self.subTest(route=route, moment=mid):
                    if mid in (522211, 522310, 522313):
                        self.assertEqual(start['inning'], 1)
                        self.assertIs(start['inningIsTop'], False)
                        self.assertIs(start['userIsHome'], True)
                        for key in ('scoreCPU', 'scoreUser', 'balls', 'strikes', 'outs'):
                            self.assertEqual(start[key], 0)
                        for base in ('First', 'Second', 'Third'):
                            self.assertIs(start['runnerOn' + base], False)
                    else:
                        self.assertEqual(start['inning'], 9)

    def test_early_starts_only_for_fresh_featured_homers(self):
        from pathlib import Path
        path = Path(olserver.HERE) / 'content/CUSA29733/r1/moments.json'
        for mid, change in ((522310, {'inning': 9}), (522313, {'outs': 1}),
                            (522211, {'cpu_runs': 1, 'user_runs': 1}), (522311, {'inning': 1})):
            data = json.loads(path.read_text(encoding='utf-8'))
            next(s for s in data['situations'] if s['id'] == mid).update(change)
            with self.subTest(mid=mid), self.assertRaises(ValueError):
                olserver.validate_moment_content(data, ValueError, browser=True, authored_players=True)

    def test_locked_and_unlocked_moment_durations(self):
        # The three locked hitters get three outs each. The other limits match r9.
        expected = {522210: 3, 522211: 3, 522310: 3, 522311: 3, 522312: 2, 522313: 3, 522314: 2}
        reply, _ = Context().run(olserver.program_moment_reply, 'singles_mission.view_missions_by_ids',
                                 json.dumps({'moment_ids': ','.join(map(str, expected))}))
        rows = ET.fromstring(reply).findall('.//SinglesMission')
        self.assertEqual({int(row.get('Id')) for row in rows}, expected.keys())
        for row in rows:
            mid = int(row.get('Id'))
            with self.subTest(moment=mid):
                option, = json.loads(row.get('PerGameOptions'))['OptionsList']
                self.assertEqual(option['DurationData'], {'Type': 'outs', 'Value': expected[mid]})
