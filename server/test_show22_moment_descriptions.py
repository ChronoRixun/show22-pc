"""Check the names sent to the program, browser and individual Moment screens."""

from contextvars import Context
import json
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import olserver


# Freeze the r8 text independently of the active content.
ORIGINAL = {
    522210: 'Start the ninth with Tylor Megill and a one-run Mets lead. Strike out two Nationals before a run scores.',
    522211: 'Lead off with Anthony Rizzo in a tied game and hit a Yankees walk-off home run against Boston.',
    522310: 'Lead off with Babe Ruth and hit a walk-off home run against Boston.',
    522311: 'Babe Ruth leads off with two on. Score twice to beat Baltimore.',
    522312: 'Lead off with Babe Ruth and bring home both runners to beat Cleveland.',
    522313: 'Lead off with Babe Ruth in a tied game and hit a walk-off home run against Detroit.',
    522314: 'Babe Ruth leads off with one out and runners at the corners. Score two runs against Chicago.',
}


def live(item_id, name, position, team, power=0):
    return dict(item_id=item_id, roster_player_id=item_id, name=name, team_id=team, series='Live',
                display_position=position, is_hitter=position != 'SP', power_right=power, ovr=80)


class MomentDescriptions(unittest.TestCase):
    def descriptions(self, cards):
        ctx = Context()
        content = olserver.active_title_content()

        def ask(method, **query):
            reply, _ = ctx.run(olserver.program_moment_reply, 'singles_mission.' + method, json.dumps(query))
            return ET.fromstring(reply)

        with patch.object(olserver, 'all_cards', return_value=cards):
            ids = ','.join(map(str, ORIGINAL))
            missions = ask('view_missions_by_ids', moment_ids=ids)
            browser = ask('view_missions', set_ids='522201,522202,522301')
            program = ET.Element('response')
            for pid in (522101, 522350):
                olserver.authored_program_goals(program, content.programs[pid], {}, content.missions, 0,
                                                include_moments=True)
            rows = {int(row.get('Id')): row.get('Description') for row in missions.iter('SinglesMission')}
            self.assertEqual(rows, {int(row.get('Id')): row.get('Description')
                                    for row in browser.iter('SinglesMission')})
            self.assertEqual(rows, {int(row.get('id')): row.get('description')
                                    for row in program.iter('goal') if row.get('type') == '1'})
            group = ask('view_groups', group_ids='522300').find('.//Group')
            subset = ask('view_sets', group_ids='522300').find('.//Set')
            checksum = ask('get_checksum').find('.//Checksum').get('value')
            return rows, group.get('Description'), subset.get('Description'), checksum

    def test_missing_cards_follow_actual_starter_and_no_dh_leadoff(self):
        # The catcher comes first in the squad. The extra RF is the DH and has the most power.
        club = [live(1, 'Kyle Higashioka', 'C', 2, 30), live(2, 'Aaron Judge', 'RF', 2, 90),
                live(3, 'Giancarlo Stanton', 'RF', 2, 99), live(4, 'Jacob deGrom', 'SP', 17)]
        rows, group, subset, before = self.descriptions(club)
        expected = {mid: text.replace('Babe Ruth', 'Aaron Judge').replace('Anthony Rizzo', 'Aaron Judge')
                             .replace('Tylor Megill', 'Jacob deGrom') for mid, text in ORIGINAL.items()}
        self.assertEqual(rows, expected)
        self.assertIn('Aaron Judge', group)
        self.assertIn('Aaron Judge', subset)
        club[1] = live(5, 'Another Hitter', 'RF', 2, 90)
        rows, _, _, after = self.descriptions(club)
        self.assertIn('Another Hitter', rows[522310])
        self.assertNotEqual(before, after)

    def test_featured_cards_keep_every_original_byte_after_import(self):
        self.descriptions([])
        specials = [dict(item_id=item_id) for item_id in (53915, 53925, 28970)]
        rows, group, subset, _ = self.descriptions(specials)
        self.assertEqual({mid: text.encode() for mid, text in rows.items()},
                         {mid: text.encode() for mid, text in ORIGINAL.items()})
        self.assertEqual(group, 'Five short scenarios featuring Babe Ruth and the Yankees.')
        self.assertEqual(subset, 'Hit and rally with Babe Ruth in five ninth-inning challenges.')
