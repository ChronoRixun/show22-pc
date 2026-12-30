"""The disc starter can pitch Protect the Lead without the Topps Now import."""

from contextvars import Context
import unittest
from unittest.mock import patch

import olserver


class MomentPitcher(unittest.TestCase):
    def test_megill_priority_and_club_fallback(self):
        moment = olserver.active_title_content().moments[522210]
        live = dict(item_id=1017981, roster_player_id=17981, team_id=17, display_position='SP')
        special = dict(live, item_id=53915)
        for cards, expected in (([live], live), ([live, special], special), ([], None),
                                ([dict(live, team_id=1)], None), ([dict(live, roster_player_id=99)], None)):
            with self.subTest(cards=cards), patch.object(olserver, 'all_cards', return_value=cards), \
                    patch.object(olserver, 'cpu_squad', return_value=()) as squad:
                # Stop at the roster size guard before any profile access.
                Context().run(olserver.program_moment_launch, moment)
                squad.assert_called_once_with(17, featured=expected)

    def test_invalid_special_is_not_silently_replaced(self):
        moment = olserver.active_title_content().moments[522210]
        live = dict(item_id=1017981, roster_player_id=17981, team_id=17, display_position='SP')
        wrong = dict(live, item_id=53915, display_position='RF')
        with patch.object(olserver, 'all_cards', return_value=[live, wrong]), patch.object(olserver, 'cpu_squad') as squad:
            _, kind = Context().run(olserver.program_moment_launch, moment)
            self.assertEqual(kind, 'refused')
            squad.assert_not_called()
