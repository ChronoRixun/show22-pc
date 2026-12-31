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
