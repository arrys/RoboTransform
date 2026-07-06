from __future__ import annotations

from dataclasses import dataclass
from runtime import EventDataPort, EventPort, Process, System, ThreadStateMachine, Transition


class DriveController(ThreadStateMachine):
    def __init__(self):
        super().__init__('Idle', [
            Transition(source='Idle', destination='Moving', guard='on dispatch start', actions=['speed := 10;']),
            Transition(source='Moving', destination='Idle', guard='on dispatch stop', actions=['speed := 0;']),
        ])
        self.start = EventPort('start')
        self.stop = EventPort('stop')
