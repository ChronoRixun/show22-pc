"""A NEW player (no special-card import) wins and loses Babe Ruth's Moments: the club's disc team stands in for
his card, and the pay is the card version's (test_show22_moments.py): 50 Stubs and 3 Babe Ruth Starter points a
win, 250 Stubs at 9 points; a loss pays nothing and the XP grants after it still never go negative (12-28)."""

import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_show22_new_player import STATS, TEAM, new_player_server


FIRST_SWING = 522310
RUTH_CARD = 28970
RUTH_MOMENTS = (522310, 522311, 522312)        # the program's first three stages, in order
RUTH_PROGRAM = 522350
SHOW_PACK = 510001


@unittest.skipUnless(STATS.is_dir(), 'needs the local Show 22 folder')
class Show22NewPlayerWin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.layout, server = new_player_server(scratch)
        assert not Path(cls.layout.catalogue).exists()
        cls.run_ = server['load_state'].__globals__
        cls.content = cls.run_['active_title_content']()
        cls.run_['reply_body']('arena_team.create', 'normal', json.dumps(TEAM))
        cls.fresh = copy.deepcopy(cls.run_['load_state']())

    def setUp(self):
        self.run_['save_state'](copy.deepcopy(self.fresh))
        self.ask('textures.screen', screen='dd_navdiamonddynasty')

    def ask(self, name, **params):
        body, kind = self.run_['reply_body'](name, 'normal', json.dumps(params))
        result = ET.fromstring(body[body.index('<result'):])
        self.assertEqual(result.findtext('status/id'), '0', (name, kind, body[:512]))
        return result.find('response')

    def state(self):
        return self.run_['load_state'](migrate_team=False)

    def stubs(self):
        return self.state().get('profile', {}).get('stubs', 0)

    def points(self):
        return int(self.ask('program.view', program_id=RUTH_PROGRAM).find('program').get('tickets_earned'))

    def launch(self, moment_id):
        moment = self.content.moments[moment_id]
        self.assertEqual(moment['player_item_id'], RUTH_CARD)
        teams = self.ask('singles_mission.view_teams', team_ids=moment['team_id'])
        self.assertEqual(teams.find('arena_team').get('id'), str(moment['team_id']))
        players = teams.findall('arena_players/arena_player')
        self.assertEqual(len(players), 26)
        # The club's disc team plays: Ruth's special card is not in this player's catalogue or lineup.
        self.assertNotIn(str(RUTH_CARD), [player.get('item_id') for player in players])
        opponent = self.ask('arena_team.view', team_id=moment['opponent_club'], squad_type=0)
        self.assertEqual(len(opponent.findall('.//arena_player')), 26)
        self.assertEqual(self.ask('raids.start_node').find('raid').get('started'), '1')

    def score(self, moment_id, won):
        target = {'home_run': 1, 'pitching_strikeouts': 2, 'walk_off_runs': 2}[
            self.content.moments[moment_id]['objective']]
        data = {'winning_totals': [{'id': -1, 'value': target if won else 0, 'success': won}], 'losing_totals': []}
        row = self.ask('singles_mission.score_post', mission_id=moment_id, game_id=0,
                       winning_criteria_achieved='true' if won else 'false',
                       losing_criteria_achieved='false' if won else 'true',
                       data=json.dumps(data)).find('SinglesMissionProgress')
        self.assertEqual((row.get('state'), row.get('games_completed')), ('4', '1') if won else ('0', '0'))

    def test_homer_descriptions_name_the_actual_disc_leadoff(self):
        reply = self.ask('singles_mission.view_missions_by_ids', moment_ids='522211,522310,522313')
        rows = reply.findall('.//SinglesMission')
        self.assertEqual(len(rows), 3)
        for row in rows:
            moment = self.content.moments[int(row.get('Id'))]
            team = self.ask('singles_mission.view_teams', team_ids=moment['team_id'])
            lead, = (p for p in team.iter('arena_player') if p.get('rwodh_ord') == '0')
            self.assertIn(lead.get('name'), row.get('Description'))
            self.assertIn('before he makes 3 outs', row.get('Description'))

    def test_protect_the_lead_uses_disc_megill_in_the_closer_slot(self):
        reply = self.ask('singles_mission.view_teams', team_ids=12210)
        players = reply.findall('arena_players/arena_player')
        closer, = (p for p in players if p.get('pitching_role') == '2')
        self.assertEqual((closer.get('item_id'), closer.get('role'), closer.get('pitching_position')),
                         ('1017981', '2', '0'))
        self.assertEqual(len([p for p in players if p.get('pitching_role') == '1']), 5)
        self.assertEqual(len({p.get('roster_player_id') for p in players}), 26)
        self.assertEqual(self.run_['card_by_id'](1017981)['display_position'], 'SP')

    def test_ruth_card_is_absent(self):
        self.assertIsNone(self.run_['card_by_id'](RUTH_CARD))
        self.assertNotIn(RUTH_CARD, {card['item_id'] for card in self.run_['all_cards']()})
        self.assertEqual(self.content.moments[FIRST_SWING]['name'], 'First Swing in the Bronx')

    def test_first_swing_win_pays_like_the_card_version(self):
        before = self.stubs()
        self.assertEqual(self.points(), 0)
        self.launch(FIRST_SWING)
        self.score(FIRST_SWING, won=True)
        self.assertEqual(self.stubs() - before, 50)
        self.assertEqual(self.points(), 3)
        self.assertEqual(self.state()['profile']['authored_programs'][str(RUTH_PROGRAM)]['moment_wins'],
                         [FIRST_SWING])

    def test_three_ruth_wins_reach_nine_points_and_250_stubs(self):
        before = self.stubs()
        for number, moment_id in enumerate(RUTH_MOMENTS, 1):
            with self.subTest(moment=moment_id):
                self.launch(moment_id)
                self.score(moment_id, won=True)
                self.assertEqual(self.points(), 3 * number)
                paid = 50 * number + (250 if number == 3 else 0)
                self.assertEqual(self.stubs() - before, paid)
        # The 6-point tier pays The Show Pack, as with the card.
        owned = self.state().get('pack_shop', {}).get('owned_packs', {})
        self.assertEqual(sorted(owned.values()), [SHOW_PACK])

    def test_a_lost_first_swing_pays_nothing_and_costs_no_xp(self):
        before_stubs = self.stubs()
        self.launch(FIRST_SWING)
        self.score(FIRST_SWING, won=False)
        self.assertEqual(self.stubs(), before_stubs)
        self.assertEqual(self.points(), 0)
        self.assertNotIn(str(RUTH_PROGRAM), self.state().get('profile', {}).get('authored_programs', {}))
        # The grants the game sends after the lost Moment (3 PA +15, 3 K -30): negative grants count 0.
        before_xp = self.state().get('profile', {}).get('xp', 0)
        grants = b''.join(struct.pack('<IQ', idx, 1700000000 + n) + bytes(6)
                          for n, idx in enumerate((6, 7, 6, 7, 6, 7)))
        self.run_['xp_grant_answer'](struct.pack('<I', 6) + grants + bytes(16))
        self.assertEqual(self.state()['profile']['xp'] - before_xp, 45)


if __name__ == '__main__':
    unittest.main()
