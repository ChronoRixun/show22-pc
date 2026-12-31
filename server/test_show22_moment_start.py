"""The Mets have the full ninth to get two strikeouts."""

from contextvars import Context
import json
import unittest
import xml.etree.ElementTree as ET

import olserver


class MomentStart(unittest.TestCase):
    def test_only_protect_the_lead_starts_with_the_closer(self):
        ids = {522210, 522211, 522310, 522311, 522312, 522313, 522314}
        for method, query in (
            ('view_missions_by_ids', {'moment_ids': ','.join(map(str, sorted(ids)))}),
            ('view_missions', {'set_ids': '522201,522202,522301'}),
        ):
            body, _ = Context().run(olserver.program_moment_reply, 'singles_mission.' + method, json.dumps(query))
            rows = ET.fromstring(body).findall('.//SinglesMission')
            self.assertEqual({int(r.get('Id')) for r in rows}, ids)
            for row in rows:
                mid = int(row.get('Id'))
                option, = json.loads(row.get('PerGameOptions'))['OptionsList']
                start = option['StartingSituationData']
                with self.subTest(method=method, moment=mid):
                    self.assertIs(start['userCurrentPitcherIsStarter'], mid != 522210)
                    self.assertEqual(start['userCurrentPitcher'], 7 if mid == 522210 else 0)
                    self.assertIs(start['cpuCurrentPitcherIsStarter'], True)
                    self.assertEqual(start['cpuCurrentPitcher'], 0)

    def test_protect_the_lead_has_room_for_a_non_strikeout(self):
        ctx = Context()
        text, _ = ctx.run(olserver.program_moment_reply, 'singles_mission.view_missions_by_ids',
                          '{"moment_ids":"522210"}')
        row = ET.fromstring(text).find('.//SinglesMission')
        option, = json.loads(row.get('PerGameOptions'))['OptionsList']
        goal, = json.loads(row.get('WinningCriteriaDetail'))['stat_conditions']
        text, _ = ctx.run(olserver.program_moment_reply, 'arena_tutorial.singles_mission.view_situations', '{}')
        start = json.loads(ET.fromstring(text).find('.//Situation').get('data'))
        self.assertEqual((start['inning'], start['inningIsTop'], start['outs']), (9, True, 0))
        self.assertEqual((start['scoreUser'], start['scoreCPU']), (2, 1))
        self.assertEqual(option['DurationData'], {'Type': 'outs', 'Value': 3})
        self.assertEqual((goal['field'], goal['value']), ('K', 2))
