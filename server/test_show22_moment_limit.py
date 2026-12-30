"""Keep the run limit enforceable and describe the successful outcome."""

import json
import unittest
import xml.etree.ElementTree as ET

import olserver


class MomentLimit(unittest.TestCase):
    def test_only_the_pitching_moment_has_a_run_limit(self):
        content = olserver.active_title_content()
        for mid, moment in content.moments.items():
            with self.subTest(mid=mid):
                root = ET.Element('response')
                olserver.program_moment_definition(root, moment, content.situations[moment['situation_id']])
                rules = json.loads(root[0].get('LosingCriteriaDetail'))['stat_conditions']
                if mid != 522210:
                    self.assertEqual(rules, [])
                    continue
                limit, = rules
                self.assertEqual((limit['mode'], limit['field'], limit['condition'], limit['value'], limit['id']),
                                 ('pitching', 'RUNS', '>=', 1, -1))
                for suffix in ('post', 'post_singular'):
                    self.assertEqual(limit['pre'] + str(limit['value']) + limit[suffix], 'Allow fewer than 1 run')
        self.assertEqual(json.loads(olserver.showdown_blue_criteria('HR', 1))['stat_conditions'][0]['pre'], 'Reach ')
