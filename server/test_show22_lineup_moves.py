"""The Show 24 game sent these Manage Squad requests on 2026-12-30. Show 22 has the same handlers."""
import copy
import unittest

import olserver as server

SQUAD = {'lineup': [[10, 8], [20, 2], [30, 4], [40, 7], [50, 9]], 'bench': [60, 70], 'starters': [80, 81], 'relief': [90, 91]}


class LineupMoves(unittest.TestCase):
    def swap(self, **request):
        squad = copy.deepcopy(SQUAD)
        self.assertTrue(server.swap_squad_slots(squad, request))
        return squad

    def test_move_on_the_field_trades_the_positions(self):
        squad = self.swap(slot_from='3', slot_to='0')
        self.assertEqual(squad['lineup'], [[10, 7], [20, 2], [30, 4], [40, 8], [50, 9]])      # the batting order stays

    def test_the_batting_order_page_trades_the_places(self):
        squad = self.swap(slot_from='0', slot_to='1', type1='lineup', type2='lineup')
        self.assertEqual(squad['lineup'], [[20, 2], [10, 8], [30, 4], [40, 7], [50, 9]])      # everybody keeps the position

    def test_a_bench_player_takes_place_and_position(self):
        squad = self.swap(slot_from='1', slot_to='2', type1='bench', type2='lineup')
        self.assertEqual((squad['lineup'][2], squad['bench']), ([70, 4], [60, 30]))

    def test_pitchers_trade_their_places(self):
        self.assertEqual(self.swap(slot_from=0, slot_to=1, type1='starters', type2='starters')['starters'], [81, 80])
        self.assertEqual(self.swap(slot_from=0, slot_to=1, type1='starters', type2='relief')['relief'], [90, 80])

    def test_a_place_that_is_not_there_changes_nothing(self):
        for request in (dict(slot_from='0', slot_to='9'), dict(slot_from='x', slot_to='1'), dict(slot_from='0'), {}):
            squad = copy.deepcopy(SQUAD)
            self.assertFalse(server.swap_squad_slots(squad, request))
            self.assertEqual(squad, SQUAD)


if __name__ == '__main__':
    unittest.main()
