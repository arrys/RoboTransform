from __future__ import annotations

from dataclasses import dataclass
from runtime import ActionSpec, EventDataPort, EventPort, GuardSpec, Process, System, ThreadStateMachine, Transition


class DriveController(ThreadStateMachine):
    def __init__(self):
        super().__init__('Idle', [
            Transition(source='Idle', destination='Moving', guard=GuardSpec(expression='on dispatch start', kind='dispatch', parts=['on dispatch start']), actions=[ActionSpec(text='speed := 10;', kind='assignment', source=None)]),
            Transition(source='Moving', destination='Idle', guard=GuardSpec(expression='on dispatch stop', kind='dispatch', parts=['on dispatch stop']), actions=[ActionSpec(text='speed := 0;', kind='assignment', source=None)]),
        ])
        self.start = EventPort('start')
        self.stop = EventPort('stop')
