import tempfile
import unittest
from unittest.mock import Mock

from app.controller_inputs import ControllerInputs
from app.midi_programs import MidiProgramRecall, program_message
from app.model import Application, validate_project


class MidiProgramTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.app = Application(root.name)
        self.midi = Mock(output='connected')
        self.recall = MidiProgramRecall()

    def sound(self, pad, channel, program, recall=True, external=True):
        self.app.project['groups'][0]['pads'][pad].update(channel=channel, routing=dict(
            midi_send=external, midi_program=program, midi_program_recall=recall))

    def test_program_numbering(self):
        self.assertEqual(program_message(1, 1), b'\xc0\x00')
        self.assertEqual(program_message(16, 128), b'\xcf\x7f')

    def test_recall_waits_for_port_and_sends_once_per_project(self):
        self.sound(0, 1, 1)
        self.sound(1, 1, 1)
        self.sound(2, 16, 128)
        self.sound(3, 5, 1, recall=False)
        self.sound(4, 6, 1, external=False)
        self.sound(5, 7, 0)
        self.midi.output = None
        self.recall.poll(self.app, self.midi)
        self.midi.send.assert_not_called()
        self.midi.output = 'connected'
        self.recall.poll(self.app, self.midi)
        self.app.project_generation += 1  # Other edits can advance this generation.
        self.recall.poll(self.app, self.midi)
        self.midi.send.assert_called_once_with(b'\xc0\x00\xcf\x7f')

        self.app.project['file_id'] = 'PROJECT-0001'
        self.app.save()
        self.app.load_project(self.app.active_project_file())
        self.recall.poll(self.app, self.midi)
        self.assertEqual(self.midi.send.call_count, 2)
        self.assertEqual(self.midi.send.call_args.args, (b'\xc0\x00\xcf\x7f',))

    def test_conflicts_skip_only_the_affected_channel(self):
        self.sound(0, 2, 12)
        self.sound(1, 2, 13)
        self.sound(2, 3, 14)
        self.recall.poll(self.app, self.midi)
        self.midi.send.assert_called_once_with(b'\xc2\x0d')
        self.assertIn('CONFLICT CH 2', self.app.message)

    def test_scope_and_settings_from_mk3_controls(self):
        from app.mk3_surface import Mk3Surface

        app = self.app
        app.page = 'CHANNEL'
        app.control_level = 2
        app.channel_page = 3
        surface = Mk3Surface(app, ControllerInputs(app))
        self.assertEqual(surface.softkeys()[3], 'SEND')
        surface.rotate(2, 1)  # External MIDI on.
        surface.rotate(4, 2)  # Channel 3.
        surface.rotate(5, 7)  # Program 007.
        surface.rotate(6, 1)  # Recall on load.
        self.assertFalse(any(action == 'midi_program' for action, _ in app.actions))
        surface.button('DISPLAY 4', True)
        surface.button('DISPLAY 4', False)
        self.assertIn(('midi_program', (0, app.settings['midi_out'], (3, 7))), app.actions)
        self.assertTrue(app.track()['routing']['midi_program_recall'])
        validate_project(app.project)
