"""Offline coverage of Show 22 authored content using the installed disc and card pool."""

import copy
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_pvp_postgame import score, score_bytes
from card_import import read_links
from test_show22_cards import LINKS, PAGES, STATS, installed_server


APRIL = 522101
TOPPS_NOW = 522210
APRIL_AWARDS = 522211
SHOW_PACK = 510001
GOLD_PACK = 510064
DIAMOND_PACK = 510065
RUTH_CARD = 28970
RUTH_MOMENTS = range(522310, 522315)
RUTH_PROGRAM = 522350


@unittest.skipUnless(STATS.is_dir() and PAGES.is_dir(), 'needs the local Show 22 folder and saved card pages')
class Show22Moments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        here = os.getcwd()
        try:
            _, server = installed_server(scratch)
        finally:
            os.chdir(here)
        cls.run_ = server['load_state'].__globals__
        cls.fresh = copy.deepcopy(cls.run_['load_state']())
        cls.content = cls.run_['active_title_content']()

    def setUp(self):
        self.run_['save_state'](copy.deepcopy(self.fresh))
        self.ask('textures.screen', screen='dd_navdiamonddynasty')
        self.game_number = 0

    def ask(self, name, **params):
        body, _ = self.run_['reply_body'](name, 'made', json.dumps(params))
        result = ET.fromstring(body[body.index('<result'):])
        self.assertEqual(result.findtext('status/id'), '0', body[:512])
        return result.find('response')

    def program(self, id_=APRIL):
        return self.ask('program.view', program_id=id_).find('program')

    def state(self):
        return self.run_['load_state'](migrate_team=False)

    def stubs(self):
        return self.state().get('profile', {}).get('stubs', 0)

    def packs(self):
        return self.state().get('pack_shop', {}).get('owned_packs', {})

    def launch(self, moment_id):
        moment = self.content.moments[moment_id]
        teams = self.ask('singles_mission.view_teams', team_ids=moment['team_id'])
        roster = teams.find('arena_team')
        self.assertEqual(roster.get('id'), str(moment['team_id']))
        players = teams.findall('arena_players/arena_player')
        self.assertEqual(len(players), 26)
        opponent = self.ask('arena_team.view', team_id=moment['opponent_club'], squad_type=0)
        self.assertEqual(len(opponent.findall('.//arena_player')), 26)
        self.assertEqual(self.ask('raids.start_node').find('raid').get('started'), '1')
        return players

    def win(self, moment_id):
        target = {'home_run': 1, 'pitching_strikeouts': 2, 'walk_off_runs': 2}[
            self.content.moments[moment_id]['objective']]
        data = {'winning_totals': [{'id': -1, 'value': target, 'success': True}], 'losing_totals': []}
        row = self.ask('singles_mission.score_post', mission_id=moment_id, game_id=0,
                       winning_criteria_achieved='true', losing_criteria_achieved='false',
                       data=json.dumps(data)).find('SinglesMissionProgress')
        self.assertEqual((row.get('state'), row.get('games_completed')), ('4', '1'))

    def cpu_game_with_pxp(self):
        self.game_number += 1
        local = self.run_['DD_TEAM_ID']
        account = self.run_['ACCOUNT_ID']
        local_pitcher = self.run_['current_squad']()[3][0]['item_id']
        opponent_pitcher = self.run_['cpu_squad'](8)[3][0]['item_id']
        record = score('FINISHED', home=5, away=2, scheduled=9, home_outs=27, away_outs=24)
        data = bytearray(score_bytes(record, game_type='ARENA', sub_mode=3,
                                     game_id=f'{self.game_number:032x}', players=(account, 0), teams=(local, 8)))
        # Fill the compact card rows in the shared two-pitcher score fixture.
        # Each row is 55 bytes of identity, two empty strings, and 129 stat bytes.
        row_size = 55 + 2 * 4 + 63 + 66
        vector_size = 4 + row_size
        for index, (team, pitcher) in enumerate(((local, local_pitcher), (8, opponent_pitcher))):
            start = len(data) - (2 - index) * vector_size + 4
            struct.pack_into('<iiQi', data, start, pitcher, pitcher, team, pitcher)
        self.run_['game_create']('{}', data)
        return data

    def test_title_content_and_program_list(self):
        self.assertEqual(set(self.content.programs), {APRIL, RUTH_PROGRAM})
        self.assertTrue({TOPPS_NOW, APRIL_AWARDS} <= self.content.moments.keys())
        self.assertFalse(self.content.showdowns or self.content.team_affinity)
        monthly = self.ask('program.list', program_group_id=10005)
        self.assertEqual(monthly.find('programs/program').get('id'), str(APRIL))
        featured = self.ask('program.list', program_group_id=10000)
        self.assertEqual(featured.find('programs/program').get('name'), 'Faces of the Franchise')
        self.assertEqual([stage.get('is_unlocked') for stage in self.program().iter('stage')], ['1', '0', '0'])
        self.assertEqual(len(self.program(1).findall('rewards/reward')), 36)

    def test_browser_definitions_situations_and_launches(self):
        groups = self.ask('singles_mission.get_groups_list').find('SinglesMissionGroups')
        self.assertIn('522200', groups.get('ids').split(','))
        sets = self.ask('singles_mission.view_sets', group_ids=522200)
        self.assertEqual([row.get('Id') for row in sets.iter('Set')], ['522201', '522202'])
        definitions = self.ask('singles_mission.view_missions', set_ids='522201,522202')
        rows = list(definitions.iter('SinglesMission'))
        self.assertEqual([row.get('Id') for row in rows], [str(TOPPS_NOW), str(APRIL_AWARDS)])
        for row, expected in zip(rows, [('K', True), ('HR', False)]):
            with self.subTest(moment=row.get('Id')):
                self.assertEqual(row.get('Repeatable'), 'true')
                criteria = json.loads(row.get('WinningCriteriaDetail'))['stat_conditions'][0]
                self.assertEqual(criteria['field'], expected[0])
                mid = int(row.get('Id'))
                response = self.ask('singles_mission.view_situations', situation_ids=mid)
                data = json.loads(response.find('Situation').get('data'))
                self.assertEqual((data['inning'], data['inningIsTop']), (9 if mid == TOPPS_NOW else 1, expected[1]))
                players = self.launch(mid)
                card, = (player for player in players
                         if player.get('item_id') == str(self.content.moments[mid]['player_item_id']))
                if mid == TOPPS_NOW:
                    self.assertEqual((card.get('role'), card.get('pitching_role'), card.get('pitching_position')),
                                     ('2', '2', '0'))
                    self.assertEqual(len([p for p in players if p.get('pitching_role') == '1']), 5)
                    self.assertEqual(len({p.get('roster_player_id') for p in players}), 26)
                else:
                    self.assertEqual(card.get('rwdh_ord'), '0')

    def test_featured_homer_starters_and_batters(self):
        for mid, hitter, pitcher in ((522211, 53925, 14429), (522310, 28970, 14429), (522313, 28970, 15795)):
            with self.subTest(mid=mid):
                players = self.launch(mid)
                lead, = (p for p in players if p.get('rwodh_ord') == '0')
                self.assertEqual(lead.get('item_id'), str(hitter))
                opponent = self.ask('arena_team.view_by_team', team_id=self.content.moments[mid]['opponent_club'],
                                    squad_type=0)
                first, = (p for p in opponent.iter('arena_player')
                          if (p.get('pitching_role'), p.get('pitching_position')) == ('1', '0'))
                self.assertEqual((first.get('roster_player_id'), first.get('player_stats')), (str(pitcher), '255'))

    def test_all_five_ruth_scenarios_use_his_disc_player(self):
        definitions = self.ask('singles_mission.view_missions', set_ids=522301)
        self.assertEqual([int(row.get('Id')) for row in definitions.iter('SinglesMission')], list(RUTH_MOMENTS))
        self.assertEqual(read_links(LINKS)[RUTH_CARD], 3008)
        initial = self.stubs()
        for mid in RUTH_MOMENTS:
            with self.subTest(moment=mid):
                players = self.launch(mid)
                ruth, = (player for player in players if player.get('roster_player_id') == '3008')
                self.assertEqual((ruth.get('name'), ruth.get('item_id'), ruth.get('rwdh_ord')),
                                 ('Babe Ruth', str(RUTH_CARD), '0'))
                self.win(mid)
        # 5 x 50 Stubs per Moment, plus the Babe Ruth Starter program's 250-Stubs tier at 9 points.
        self.assertEqual(self.stubs(), initial + 250 + 250)
        self.launch(RUTH_MOMENTS[0])
        self.win(RUTH_MOMENTS[0])
        self.assertEqual(self.stubs(), initial + 550)

    def test_plain_program_goals_have_no_exchange_button(self):
        # type_tab 0 showed a dead "View Exchange" button on the April tasks (tour 4, 12-22).
        rows = [goal for goal in self.program().iter('goal') if goal.get('type') == '2']
        self.assertTrue(rows)
        self.assertEqual({goal.get('type_tab') for goal in rows}, {'3'})

    def test_a_lost_moment_costs_no_xp(self):
        # 12-23 (signin-062120): a lost Moment sent 3 plate appearances (+15) and 3 strikeouts (-30) = -45 XP.
        # Supervisor: nobody loses XP for trying; negative grants count 0.
        import struct
        before = self.state().get('profile', {}).get('xp', 0)
        grants = b''.join(struct.pack('<IQ', idx, 1700000000 + n) + bytes(6) for n, idx in enumerate((6, 7, 6, 7, 6, 7)))
        self.run_['xp_grant_answer'](struct.pack('<I', 6) + grants + bytes(16))
        self.assertEqual(self.state()['profile']['xp'] - before, 45)

    def test_ruth_page_names_moments_and_shows_the_stubs_icon(self):
        # 12-22 (signin-170053): "Where to Play: 0", "Complete ... goals in Play vs. CPU" and an XP icon on the
        # 250-Stubs tier. Strip texture slot 0 = XP, 1 = Stubs (reports/show22/dd-server/program-page-fields.md).
        page = self.program(RUTH_PROGRAM)
        leaves = [goal for goal in page.iter('goal') if goal.get('type') == '2']
        self.assertTrue(leaves)
        self.assertEqual({goal.get('mode_name') for goal in leaves}, {'Moments'})
        for group in page.iter('goals'):
            if group.get('is_group') == '1' and group.get('type') == '2':
                self.assertEqual(group.get('mode_name'), 'Moments')
                self.assertNotIn('Play vs. CPU', group.get('description'))
        stubs = [row for row in page.iter('reward') if row.get('name') == 'Stubs']
        self.assertEqual(len(stubs), 1)
        extra = stubs[0].find('extras/extra')
        self.assertEqual((extra.get('type_index'), extra.get('amount'), extra.get('label')), ('1', '250', 'Stubs'))
        self.assertEqual(stubs[0].get('display_index'), '2')

    def test_ruth_starter_program_pays_only_through_its_moments(self):
        # 12-22: Show 22 reaches Moments only through program stages, so the five Ruth Moments got a program.
        listed = self.ask('program.list', program_group_id=10005)
        self.assertIn(str(RUTH_PROGRAM), [row.get('id') for row in listed.iter('program')])
        self.cpu_game_with_pxp()                                    # a won CPU game does not count here
        self.assertEqual(self.program(RUTH_PROGRAM).get('tickets_earned'), '0')
        for lap in (1, 2):                                          # repeats: nothing one-time
            for number, moment_id in enumerate(RUTH_MOMENTS, 1):
                if not (lap == 2 and number == 1):               # a finished lap restarts on its next credit
                    self.assertEqual(self.program(RUTH_PROGRAM).get('current_stage'), str(number - 1))
                self.launch(moment_id)
                self.win(moment_id)
                if number < 5:
                    self.assertEqual(self.program(RUTH_PROGRAM).get('tickets_earned'), str(3 * number))
            self.assertEqual(self.state()['profile']['authored_programs'][str(RUTH_PROGRAM)]['cycle'], lap)
        # Each lap pays one The Show Pack at 6 and one Gold or Better pack at 15; the CPU game above paid
        # the April program's stage-1 Show Pack.
        self.assertEqual(sorted(self.packs().values()), [SHOW_PACK] * 3 + [GOLD_PACK] * 2)

    def test_april_stages_repeat_and_every_pack_opens(self):
        for lap in (1, 2):
            lap_start = self.stubs()
            self.launch(TOPPS_NOW)
            self.win(TOPPS_NOW)
            self.assertEqual((self.program().get('tickets_earned'), self.program().get('current_stage')), ('65', '1'))
            self.assertEqual(sorted(self.packs().values()), [SHOW_PACK])
            self.win(TOPPS_NOW)
            self.assertEqual(sorted(self.packs().values()), [SHOW_PACK])
            self.assertEqual(self.stubs(), lap_start + 75)

            self.launch(APRIL_AWARDS)
            self.win(APRIL_AWARDS)
            self.assertEqual(self.program().get('tickets_earned'), '125')
            self.assertEqual(sorted(self.packs().values()), [SHOW_PACK, GOLD_PACK])

            data = self.cpu_game_with_pxp()
            self.assertEqual((self.program().get('tickets_earned'), self.program().get('current_stage')), ('175', '2'))
            before_last_game = self.stubs()
            self.run_['game_create']('{}', data)
            self.assertEqual(self.program().get('tickets_earned'), '175')
            self.assertEqual(self.stubs(), before_last_game)
            self.cpu_game_with_pxp()
            row = self.program()
            self.assertEqual((row.get('tickets_earned'), row.get('is_complete')), ('215', '1'))
            self.assertEqual(self.state()['profile']['authored_programs'][str(APRIL)]['cycle'], lap)
            # The second win also pays the repeatable 100-Stubs win and 50-Stubs two-game dailies.
            self.assertEqual(self.stubs() - before_last_game, self.run_['STUBS_PER_GAME'] + 150 + 300)

            owned = self.packs()
            self.assertEqual(sorted(owned.values()), [SHOW_PACK, GOLD_PACK, DIAMOND_PACK])
            for item in owned:
                opened = self.ask('inventory.open_pack', item_id=int(item))
                self.assertTrue(opened.findall('items/*'))
            self.assertEqual(self.packs(), {})


if __name__ == '__main__':
    unittest.main()
