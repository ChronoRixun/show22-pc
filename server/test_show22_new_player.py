"""A NEW player: an install WITHOUT the special-card import (warm-up 12-28, T:/Projects/show22/warmup-1228/log.md).

Every other Show 22 mode test imports the saved card pages first (test_show22_cards.installed_server), so none of
them saw this player."""

import json
from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET

import olserver

HERE = Path(olserver.HERE)
GAME = Path(olserver.ROOT) / 'Extracted/CUSA29733'
STATS = GAME / 'FRONTEND/STATS'
TEAM = {'abbreviation': 'ATL', 'audio_comm_location': 1011, 'audio_comm_name': 2224, 'location': 'Atlanta',
        'name': 'Trojans', 'primary_brightness': 172, 'primary_hue': 250, 'primary_saturation': 220,
        'secondary_brightness': 54, 'secondary_hue': 158, 'secondary_saturation': 174,
        'tertiary_brightness': 255, 'tertiary_hue': 0, 'tertiary_saturation': 0}


def new_player_server(scratch):
    """The server as a new install runs it: the real disc folder, no import-cache, a new profile."""
    record = scratch / 'data/games/CUSA29733/game.json'
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({'schema': 1, 'title_id': 'CUSA29733', 'mode': 'in_place',
                                  'base': {'version': '1.00', 'path': str(GAME)}}), encoding='utf-8')
    layout = olserver.resolve_layout(str(HERE), olserver.ROOT, str(scratch))
    Path(layout.work).mkdir(parents=True)
    return layout, runpy.run_path(str(HERE / 'olserver.py'), {'_INHERITED_LAYOUT': layout})


@unittest.skipUnless(STATS.is_dir(), 'needs the local Show 22 folder')
class Show22NewPlayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.layout, cls.server = new_player_server(scratch)
        assert not Path(cls.layout.catalogue).exists()
        cls.call('arena_team.create', TEAM)

    @classmethod
    def call(cls, name, query=None):
        text, kind = cls.server['reply_body'](name, 'normal', json.dumps(query or {}))
        return ET.fromstring(text), kind

    def ok(self, name, query=None):
        root, kind = self.call(name, query)
        self.assertEqual(root.findtext('status/id'), '0', (name, kind, root.findtext('status/message')))
        return root.find('response')

    def test_every_moment_starts_without_the_special_cards(self):
        """r6: 0 of 7 ('The local Moment needs its featured player card.'); the club's disc team plays instead."""
        content = self.server['active_title_content']()
        ids = {card['item_id'] for card in self.server['all_cards']()}
        moments = list(content.moments.values())
        self.assertEqual(len(moments), 7)
        self.assertFalse({m['player_item_id'] for m in moments if m.get('player_item_id')} & ids)
        started, refused = [], {}
        for moment in moments:
            group = [m['id'] for m in moments if m['set_id'] == moment['set_id']]
            self.ok('singles_mission.view_missions_by_ids', {'moment_ids': ','.join(map(str, group))})
            root, kind = self.call('singles_mission.view_teams', {'team_ids': str(moment['team_id'])})
            players = root.findall('.//arena_player')
            opponent = self.ok('arena_team.view', {'team_id': moment['opponent_club'], 'squad_type': 0})
            if kind == 'moment roster' and len(players) == 26 and len(opponent.findall('.//arena_player')) == 26:
                started.append(moment['name'])
            else:
                refused[moment['name']] = root.findtext('status/message')
        self.assertEqual((len(started), refused), (7, {}))

    def test_each_moment_team_wears_its_own_clubs_uniform(self):
        """Show 22 finds a stock kit as (club's first row + kit) in its per-club table (0x197dc3b-0x197dc5d: row =
        CLUB_ROWS[club] + kit, entry = TABLE + row * 40), so the value carries the club in its low 32 bits and the
        kit WITHIN that club (packed_uniform). Show 24's trap (a club-relative number read from the list of all
        uniforms: Baltimore for 26 of 27 clubs) cannot happen with this format; this keeps every Moment club on it."""
        moments = list(self.server['active_title_content']().moments.values())
        clubs = set()
        for moment in moments:
            club, opponent = moment['user_club'], moment['opponent_club']
            clubs |= {club, opponent}
            root, kind = self.call('singles_mission.view_teams', {'team_ids': str(moment['team_id'])})
            self.assertEqual(kind, 'moment roster')
            team = root.find('response/arena_team')
            other = self.ok('arena_team.view', {'team_id': opponent, 'squad_type': 0}).find('arena_team')
            for side, wearer, wanted in (('mine', team, club), ('opponent', other, opponent)):
                with self.subTest(moment=moment['name'], side=side):
                    home, away = (int(wearer.get(f'{s}_uniform_team_id')) for s in ('home', 'away'))
                    self.assertEqual((home & 0xffffffff, away & 0xffffffff), (wanted, wanted))
                    self.assertEqual((home >> 32 & 0xff, away >> 32 & 0xff),
                                     (self.server['HOME_KIT'], self.server['ROAD_KIT'][wanted]))
            self.assertEqual(team.get('jersey_team_id'), str(club))
        self.assertGreater(len(clubs), 1)

    def test_a_present_but_wrong_featured_card_still_refuses(self):
        # The club's team stands in only for a card that is not there; a content error stays visible.
        moment = dict(next(iter(self.server['active_title_content']().moments.values())))
        other = next(c for c in self.server['all_cards']() if c['team_id'] not in (-1, moment['user_club']))
        moment['player_item_id'] = other['item_id']
        _, kind = self.server['program_moment_launch'](moment)
        self.assertEqual(kind, 'refused')

    def test_mini_seasons_team_rows_carry_show_22_names(self):
        """Show 22 reads teamPlayerId and stadiumId by name; r6 sent only Show 23's hash aliases."""
        self.ok('arena_team.universal_profile_stats', {'player_id': self.server['ACCOUNT_ID']})
        reply = self.ok('arena_mini_season.enter', {'start_new': 0})
        rows = reply.findall('mini_season/team')
        self.assertEqual(len(rows), 8)
        owners = self.server['MINI_OWNERS']
        for row in rows:
            with self.subTest(index=row.get('index')):
                owner = str(owners[int(row.get('index'))])
                self.assertEqual((row.get('teamPlayerId'), row.get('stadiumId')), (owner, '0'))
                self.assertEqual((row.get('ms_rxm8cf'), row.get('ms_aerqklm')), (owner, '0'))
        self.assertEqual(reply.find("mini_season/team[@index='0']").get('teamPlayerId'),
                         str(self.server['ACCOUNT_ID']))


if __name__ == '__main__':
    unittest.main()
