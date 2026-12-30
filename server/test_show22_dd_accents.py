"""Synthetic DD players at the service frame boundary."""
import unittest
from unittest.mock import patch

import olserver as server


class DDAccents(unittest.TestCase):
    def frame_body(self, service, row):
        packet = server.build_service_response(1, service, server.envelope('<response>' + row + '</response>'))
        reader = server.Reader(packet)
        self.assertEqual(reader.u32(), len(packet))
        self.assertEqual(reader.u32(), server.IDS['olServiceResponse'])
        self.assertEqual(reader.u32(), 1)
        self.assertEqual(reader.string(check_length=True), service)
        size = reader.u32()
        remaining = size
        while remaining >= 128:
            self.assertEqual(reader.u8(), (remaining & 127) | 128)
            remaining >>= 7
        self.assertEqual(reader.u8(), remaining)
        self.assertEqual(reader.left(), size)
        return reader.take(size)

    def test_team_names(self):
        card = dict(name='José Peña', item_id=1, uuid='test', team_id=0, roster_player_id=2,
                    rarity='Bronze', ovr=60, display_position='SS', quantity=1)
        with patch.object(server, 'CARD_SOURCE', 'disc'), patch.object(server, '_card_art', {'override': {}}):
            row = '<arena_player %s/>' % server.card_attrs(card)
        for service in ('arena_team.view', 'arena_team.view_by_team'):
            with self.subTest(service=service):
                body = self.frame_body(service, row)
                self.assertIn(b'first_name="Jos\xe9" last_name="Pe\xf1a"', body)
                self.assertIn(b'name="Jos\xc3\xa9 Pe\xc3\xb1a"', body)

    def test_only_supported_letters_in_roster_fields(self):
        letters = 'ÑÁÉÍÓÚñáéíóú'
        row = f'<arena_player first_name="{letters}&amp;" last_name="Peñaö" />'
        body = self.frame_body('arena_team.view', row)
        self.assertIn(letters.encode('latin-1') + b'&amp;', body)
        self.assertIn('last_name="Peñaö"'.encode(), body)

    def test_other_rows_stay_utf8(self):
        for tag in ('position', 'player', 'arena_team'):
            row = f'<{tag} last_name="Peña"/>'
            self.assertIn(row.encode(), self.frame_body('arena_squad.get_loading_screen', row))

    def test_game_log_accepts_both_encodings(self):
        # The summary header, two team stat blocks and 26 counters precede the play log.
        header = server.Writer().string('ARENA').string('win').string('test').u32(0).u32(0).u64(0).string('')
        header.b.extend(bytes(24 + 16 + 8 + 7 + 4 + 8 + 2 * 35 * 4))
        header.u8(26).raw(bytes(26 * 4))
        for raw in (b'Pe\xf1a', b'Pe\xc3\xb1a'):
            data = header.b + server.Writer().string(raw).b
            self.assertEqual(server.decode_summary_record(data)['log'], 'Peña')
