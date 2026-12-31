"""DD GAME SUMMARY: the label prints created_at as it comes (FRONTEND 0x3e2854).

A test run on 12-28: r6 sent Unix seconds, the page read 'Play vs. CPU   1798441680   ScoutLocal VS CPU'."""

import unittest
import xml.etree.ElementTree as ET

import olserver as ol

TEAMS = {
    'home': dict(id=ol.DD_TEAM_ID, location='Home City', name='Hunters', owner_id=ol.ACCOUNT_ID, owner_name='Home'),
    'away': dict(id=ol.DD_TEAM_ID, location='Away City', name='Visitors', owner_id=2, owner_name='Away'),
}


class SummaryDate(unittest.TestCase):
    def summary(self, created_at):
        return ET.fromstring(ol.summary_response(TEAMS, created_at=created_at)).find('arena_game_summary')

    def test_the_summary_sends_a_date_not_a_unix_time(self):
        self.assertEqual(self.summary(1798441680).get('created_at'), '2026-12-28')
        self.assertEqual(self.summary(0).get('created_at'), '')


if __name__ == '__main__':
    unittest.main()
