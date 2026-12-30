"""Program Change on Machinista's selected external MIDI output."""


def sound_program(sound):
    routing = sound.get('routing', {})
    program = routing.get('midi_program', 0)
    channel = sound.get('channel', 1)
    if (type(program) is int and 1 <= program <= 128 and type(channel) is int and 1 <= channel <= 16
            and (sound.get('source') == 'MIDI' or routing.get('midi_send'))):
        return channel, program
    return None


def program_message(channel, program):
    return bytes((0xC0 | (channel - 1), program - 1))


class MidiProgramRecall:
    def __init__(self):
        self.recalled_project = None

    def poll(self, app, midi):
        if self.recalled_project == app.midi_program_project or not midi.output:
            return

        programs = {}
        for group in app.project['groups']:
            for sound in group['pads']:
                if sound.get('routing', {}).get('midi_program_recall'):
                    selection = sound_program(sound)
                    if selection is not None:
                        channel, program = selection
                        programs.setdefault(channel, set()).add(program)

        conflicts = [channel for channel, values in sorted(programs.items()) if len(values) > 1]
        messages = b''.join(program_message(channel, next(iter(values)))
                            for channel, values in sorted(programs.items()) if len(values) == 1)
        if messages:
            midi.send(messages)
        if conflicts:
            app.message = 'MIDI RECALL CONFLICT CH ' + ','.join(map(str, conflicts))
        self.recalled_project = app.midi_program_project
