"""Regular DD squad options. The captured profile is read only, all writes go to temporary profiles."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from uuid import uuid4
from unittest.mock import patch
import xml.etree.ElementTree as ET

import olserver as server


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / 'evidence'
R8 = HERE.parents[1] / 's22-lineup' / 'olserver.py'
GAME = HERE.parents[2] / 'Extracted' / 'CUSA29733'
KEVIN = 1015173
SMITH = 1016066
WILLIAMS = 1017961
FINAL_SAVE_SHA256 = '8db630d1b5257d1df9e9d7a35dab521d9e4f8d2c4eaa0e01f8bec4a61fee3334'


def scratch_profile(test):
    # Use ordinary directory permissions so the server can write the profile on Windows.
    folder = Path(tempfile.gettempdir()) / f'show22-squads-{uuid4()}'
    folder.mkdir()
    test.addCleanup(shutil.rmtree, folder)
    return folder


def profile():
    data = (EVIDENCE / 'owen-save-r8-1230.json').read_bytes()
    if hashlib.sha256(data).hexdigest() != FINAL_SAVE_SHA256:
        raise ValueError('Expected the final Rampage r8 save.')
    return json.loads(data)


def card(item, position, rating, name=None, **extra):
    pid = item - 1000000
    return dict(item_id=item, uuid=f'disc-player-{pid}', roster_player_id=pid, name=name or f'Player {pid}',
                team_id=1, display_position=position, is_hitter=position not in ('SP', 'RP', 'CP'),
                ovr=rating, rarity='Common', quantity=1, series='Live', **extra)


def fixture_cards(state):
    # The snapshot has starter IDs only. Use legal synthetic Commons for these and read
    # the actual pack cards from the stored opening replies. The disc test uses real ratings.
    squad = state['squad']
    # The saved field assignments are deliberately wrong for these two cards.
    natural = {SMITH: ('C', 'Kevan Smith'), WILLIAMS: ('3B', 'Luke Williams')}
    starters = []
    for item, pos in squad['lineup']:
        position, name = natural.get(item, (server.SLOT_TEXT[pos] if pos != 9 else 'LF', None))
        starters.append(card(item, position, 60, name))
    starters.extend(card(item, 'C', 60) for item in squad['bench'])
    starters.extend(card(item, 'SP', rating) for rating, item in enumerate(squad['starters'], 65))
    starters.extend(card(item, 'RP', 60) for item in squad['relief'])
    gained = [card(int(row.get('id')), row.get('display_position'), int(row.get('ovr')), row.get('name'))
              for xml in state['pack_shop']['opened_packs'].values() for row in ET.fromstring(xml).iter('item')]
    return starters, gained


def check_owner_generation(test, api, state):
    original = deepcopy(state['squad'])
    test.assertEqual(state['arena_team']['name'], 'Rampage')
    test.assertIn('disc-player-15173', state['pack_shop']['gained_cards'])
    test.assertNotIn(KEVIN, api['squad_ids'](original))
    test.assertEqual(dict(original['lineup'])[SMITH], 4)
    test.assertEqual(dict(original['lineup'])[WILLIAMS], 1)
    owned = {card['item_id']: card for card in api['cards'](state)}
    test.assertEqual((owned[KEVIN]['display_position'], owned[KEVIN]['ovr']), ('SP', 89))
    test.assertEqual(owned[SMITH]['display_position'], 'C')
    test.assertEqual(owned[WILLIAMS]['display_position'], '3B')
    lowest = min(owned[item]['ovr'] for item in original['starters'])
    expected = sorted((card for card in owned.values() if card['display_position'] == 'SP'),
                      key=lambda card: (-card['ovr'], card['item_id']))[:5]

    def lineup(action, params):
        xml, kind = api['reply_body']('arena_squad.' + action, 'empty', json.dumps(params))
        root = ET.fromstring(xml)
        test.assertEqual(root.findtext('status/id'), '0', (action, kind))
        return root.find('response/arena_lineups')

    view = {'arena_team_id': 10001, 'squad_type': 0}
    before = lineup('view_lineup', view)
    hitters = before.findall('lineup/position')
    test.assertEqual([int(row.get('id')) for row in hitters], [item for item, _ in original['lineup']])
    test.assertEqual({int(row.get('id')) for row in hitters if row.get('is_oop') == '1'}, {SMITH, WILLIAMS})
    generated = lineup('generate_lineup', {'squad_type': 0})
    saved = api['load_state']()
    squad = saved['squad']
    test.assertEqual(saved['squad_backup_r8'], original)
    for key in state.keys() - {'squad'}:
        test.assertEqual(saved[key], state[key], key)
    test.assertEqual(squad['starters'], [card['item_id'] for card in expected])
    test.assertIn(KEVIN, squad['starters'])
    dropped = set(original['starters']) - set(squad['starters'])
    test.assertIn(lowest, {owned[item]['ovr'] for item in dropped})
    test.assertLessEqual(set(api['squad_ids'](squad)), set(owned))
    api['validate_br_squad'](squad, owned)

    for reply in (generated, lineup('view_lineup', view)):
        test.assertEqual(reply.get('name'), 'Rampage')
        test.assertEqual(len(reply.findall('.//position')), 26)
        rotation = reply.findall('starters/position')
        test.assertEqual([int(row.get('id')) for row in rotation], squad['starters'])
        test.assertEqual(rotation[0].get('ovr'), '89')
        hitters = reply.findall('lineup/position')
        test.assertEqual([(int(row.get('id')), int(row.get('new_position'))) for row in hitters],
                         [tuple(row) for row in squad['lineup']])
        for row in hitters:
            test.assertEqual(row.get('is_oop'), '0', row.get('name'))
            card = owned[int(row.get('id'))]
            position = server.SLOT_TEXT[int(row.get('new_position'))]
            eligible = {card['display_position'], *(card.get('display_secondary_positions') or '').split(',')}
            test.assertIn(position, eligible | {'DH'}, card['name'])
        test.assertEqual({int(row.get('id')) for row in reply.findall('.//position')},
                         set(api['squad_ids'](squad)))


class SavedSquads(unittest.TestCase):
    def setUp(self):
        self.path = scratch_profile(self) / 'state.json'
        self.state = profile()
        base, gained = fixture_cards(self.state)
        self.catalogue = base + gained + [card(1099999, 'SP', 99), card(1099998, 'RP', 99)]
        self.original = deepcopy(self.state['squad'])
        self.enterContext(patch.multiple(
            server, STATE_FILE=str(self.path), CARD_SOURCE='disc', _cards=base, _all_cards=self.catalogue,
            _pack_players={c['roster_player_id'] for c in self.catalogue}, unlock_all_cards_enabled=lambda: False,
            player_art=lambda: {'override': {}}, live_module=lambda: None))
        self.assertTrue(server.save_state(self.state))

    def ask(self, action, status=0, **params):
        xml, kind = server.reply_body('arena_squad.' + action, 'empty', json.dumps(params))
        root = ET.fromstring(xml)
        self.assertEqual(root.findtext('status/id'), str(status), (action, kind, root.findtext('status/message')))
        return root.find('response')

    def lineup(self, action='view_lineup', **params):
        lineup = self.ask(action, **params).find('arena_lineups')
        self.assertEqual(len(lineup.findall('.//position')), 26)
        return lineup

    def test_generate_puts_the_owners_89_sp_into_the_rotation(self):
        check_owner_generation(self, vars(server), self.state)
        saved = server.load_state()
        squad = saved['squad']
        owned = {c['item_id']: c for c in server.cards(saved)}
        for group, positions in [('starters', ('SP',)), ('relief', ('RP', 'CP'))]:
            ranked = sorted((c for c in owned.values() if c['display_position'] in positions),
                            key=lambda c: (-c['ovr'], c['item_id']))
            self.assertEqual(squad[group], [c['item_id'] for c in ranked[:server._DD_ROSTER_SIZES[group]]])
        before = self.path.read_bytes()
        self.ask('generate_lineup', status=1, squad_type=0)
        self.assertEqual(self.path.read_bytes(), before)

    def test_captured_sequence_and_menu(self):
        before = self.path.read_bytes()
        menu = self.ask('rarity_counts')
        self.assertEqual(menu.find('squads').get('active'), '0')
        self.assertEqual([r.get('type') for r in menu.findall('squad_options/existing/opt')], ['1', '2', '3'])
        self.assertEqual(menu.find('squad_options/new/opt').get('type'), '6')
        self.assertEqual(self.path.read_bytes(), before)
        # Renaming frees the default name. The slot count still includes the original.
        for index, name in enumerate(('Rampage', 'Rampage2'), 1):
            new = self.lineup('dupe', duplicate='0', num_squads='1')
            self.assertEqual(new.get('name'), 'Squad 2')
            self.assertEqual(new.find('starters/position').get('id'), str(KEVIN))
            self.assertEqual(self.lineup('rename', name=name).get('name'), name)
            self.assertEqual(self.lineup(arena_team_id=10001, squad_type=0).get('name'), name)
            squads = self.ask('rarity_counts').find('squads')
            self.assertEqual(squads.get('active'), str(index))
            self.assertEqual(len(squads.findall('squad')), index + 1)
        source = server.load_state()['squad']
        copied = self.lineup('dupe', duplicate='1', num_squads='1')
        self.assertEqual(copied.get('name'), 'Squad 2')
        self.assertEqual(server.load_state()['squad'], source)
        menu = self.ask('rarity_counts')
        self.assertEqual([row.get('name') for row in menu.findall('squads/squad')],
                         ['Rampage', 'Rampage', 'Rampage2', 'Squad 2'])
        self.assertEqual(menu.find('squads').get('active'), '3')
        self.assertIsNone(menu.find('squad_options/new/opt'))
        self.ask('dupe', status=1, duplicate='0', num_squads='1')
        self.lineup('swap_player', type1='starters', slot_from=0, slot_to=1)
        self.assertNotEqual(server.load_state()['squad'], source)
        self.lineup('change', amount=-1)
        self.assertEqual(server.load_state()['squad'], source)
        self.lineup('change', index='0')
        self.assertEqual(server.load_state()['squad'], self.original)
        self.assertIn(KEVIN, server.exchange_protected_cards(server.load_state()))
        self.lineup('delete', squad_index='2')
        self.assertEqual(server.load_state()['deleted_squads'][0]['name'], 'Rampage2')
        self.assertEqual(server.load_state()['squad_backup_r8'], self.original)

    def test_repeated_delivery_creates_one_slot(self):
        cache = {}
        request = dict(name='arena_squad.dupe', params='{"duplicate":"1","num_squads":"1"}', id=72)
        first = server.conquest_transport_reply(cache, request, 'empty', None)
        self.assertEqual(ET.fromstring(first[0]).findtext('status/id'), '0')
        self.lineup('rename', name='Second')
        self.assertEqual(server.conquest_transport_reply(cache, request, 'empty', None), first)
        self.assertEqual(len(server.load_state()['saved_squads']['slots']), 2)
        self.assertEqual(self.lineup().get('name'), 'Second')

    def test_r8_reads_migrated_file_and_edits_active_roster(self):
        self.lineup('dupe', duplicate='0', num_squads='1')
        self.lineup('rename', name='A & "B"')
        self.assertEqual(self.lineup().get('name'), 'A & "B"')
        legacy = runpy.run_path(str(R8))
        old = legacy['view_lineup'].__globals__
        old.update(STATE_FILE=str(self.path), _cards=server._cards, _all_cards=self.catalogue,
                   CARD_SOURCE='disc', player_art=server.player_art, unlock_all_cards_enabled=lambda: False)
        self.assertEqual(old['load_state']()['squad'], server.load_state()['squad'])
        lineup = ET.fromstring(old['view_lineup']('{}')).find('arena_lineups')
        self.assertEqual(len(lineup.findall('.//position')), 26)
        self.assertEqual(lineup.find('starters/position').get('id'), str(KEVIN))
        old['squad_swap']('{"type1":"starters","slot_from":0,"slot_to":1}')
        self.assertEqual(self.lineup().findall('starters/position')[1].get('id'), str(KEVIN))
        self.assertEqual(server.load_state()['squad_backup_r8'], self.original)

    def test_secondary_assignment_and_multiple_editions(self):
        # Greedy primary selection takes the only shortstop who can also cover second.
        pool = deepcopy(server._cards)
        second = next(c for c in pool if c['display_position'] == '2B')
        shortstop = next(c for c in pool if c['display_position'] == 'SS')
        shortstop.update(ovr=99, display_secondary_positions='2B')
        second.update(ovr=55, display_position='SS')
        alternate = dict(shortstop, item_id=1099990, uuid='alternate', ovr=98)
        pool.append(alternate)
        with patch.object(server, 'cards', return_value=pool):
            roster = server.generate_owned_squad(self.state)
        positions = {pos: item for item, pos in roster['lineup']}
        self.assertEqual(positions[3], shortstop['item_id'])
        self.assertEqual(positions[5], second['item_id'])
        self.assertNotIn(alternate['item_id'], server.squad_ids(roster))

    def test_unlock_spent_and_placeholders_are_excluded(self):
        self.state['exchanges'] = {'spent_cards': {'disc-player-15173': 1}}
        self.state['pack_shop']['gained_cards']['disc-player-99997'] = 1
        self.catalogue.append(card(1099997, 'SP', 99, 'Test Player'))
        server.save_state(self.state)
        with patch.object(server, 'unlock_all_cards_enabled', return_value=True):
            self.lineup('generate_lineup', squad_type=0)
            state = server.load_state()
            self.assertEqual(state['squad'], state['unlocked_squad'])
            ids = set(server.squad_ids(state['squad']))
            self.assertFalse(ids & {KEVIN, 1099999, 1099998, 1099997})
            self.assertLessEqual(ids, {c['item_id'] for c in server.cards(state)})

    def test_invalid_requests_and_unfillable_roster_leave_file_untouched(self):
        before = self.path.read_bytes()
        for action, params in [('dupe', {'duplicate': '2'}), ('rename', {'name': ' '}),
                               ('delete', {}), ('change', {'index': 8}),
                               ('generate_lineup', {'squad_type': 1})]:
            self.ask(action, status=1, **params)
        with patch.object(server, 'cards', return_value=server._cards[:-1]):
            self.ask('generate_lineup', status=1, squad_type=0)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertNotIn('saved_squads', server.load_state())

    def test_missing_import_does_not_block_rename_or_switch(self):
        self.lineup('dupe', duplicate='1', num_squads='1')
        self.catalogue.remove(next(c for c in self.catalogue if c['item_id'] == self.original['bench'][0]))
        renamed = self.ask('rename', name='Missing').find('arena_lineups')
        self.assertEqual(renamed.get('name'), 'Missing')
        self.assertEqual(len(renamed.findall('.//position')), 25)
        self.ask('change', index=0)
        self.assertEqual(server.load_state()['squad'], self.original)

    def test_unknown_operation_is_logged_and_refused(self):
        xml, kind = server.reply_body('arena_squad.unsupported', 'empty', '{"slot":3}')
        self.assertEqual(ET.fromstring(xml).findtext('status/id'), '1')
        for part in ('not handled', 'arena_squad.unsupported', '{"slot":3}'):
            self.assertIn(part, kind)
        self.assertNotIn('saved_squads', server.load_state())


@unittest.skipUnless((GAME / 'FRONTEND' / 'STATS').is_dir(), 'needs the extracted Show 22 roster')
class DiscProfile(unittest.TestCase):
    def test_generate_puts_the_owners_89_sp_into_the_rotation(self):
        scratch = scratch_profile(self)
        record = scratch / 'data/games/CUSA29733/game.json'
        record.parent.mkdir(parents=True)
        record.write_text(json.dumps({'schema': 1, 'title_id': 'CUSA29733', 'mode': 'in_place',
                                      'base': {'version': '1.00', 'path': str(GAME)}}), encoding='utf-8')
        layout = server.resolve_layout(str(HERE), str(HERE.parents[2]), str(scratch))
        Path(layout.work).mkdir(parents=True)
        local = runpy.run_path(str(HERE / 'olserver.py'), {'_INHERITED_LAYOUT': layout})
        state = profile()
        self.assertTrue(local['save_state'](state))
        check_owner_generation(self, local, state)


if __name__ == '__main__':
    unittest.main()
