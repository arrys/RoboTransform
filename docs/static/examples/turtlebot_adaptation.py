from __future__ import annotations

from dataclasses import dataclass
from runtime import EventDataPort, EventPort, Process, System, ThreadStateMachine, Transition


@dataclass
class LaserScan:
    pass

@dataclass
class SpinConfig:
    pass

@dataclass
class Direction:
    pass

class TurtlebotAdaptation(Process):
    def __init__(self):
        super().__init__()
        self.laserScan = EventDataPort('laserScan')
        self.spinConfig = EventDataPort('spinConfig')
        self.monitor = None
        self.analyse = None
        self.plan = None
        self.execute = None
        self.knowledge = None

class Monitor(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForScan', [
            Transition(source='WaitForScan', destination='PublishData', guard='on dispatch laserScan', actions=['-- entry: processedData!scan;']),
            Transition(source='PublishData', destination='WaitForScan', guard=None, actions=[]),
        ])
        self.laserScan = EventDataPort('laserScan')
        self.processedData = EventDataPort('processedData')

class Analyse(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForData', [
            Transition(source='WaitForData', destination='AnalyseScan', guard='on dispatch processedData', actions=[]),
            Transition(source='AnalyseScan', destination='ReportAnomaly', guard=None, actions=['-- entry: anomalyFound;']),
            Transition(source='ReportAnomaly', destination='WaitForData', guard=None, actions=[]),
            Transition(source='WaitForData', destination='WaitForData', guard='on dispatch adaptationCompleted', actions=[]),
        ])
        self.processedData = EventDataPort('processedData')
        self.anomalyFound = EventPort('anomalyFound')
        self.adaptationCompleted = EventPort('adaptationCompleted')

class Plan(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForRequest', [
            Transition(source='WaitForRequest', destination='BuildPlan', guard='on dispatch requestPlan', actions=['-- entry: get_directions; directions?nextDirection;']),
            Transition(source='BuildPlan', destination='PublishPlan', guard=None, actions=['-- entry: planningCompleted;']),
            Transition(source='PublishPlan', destination='WaitForRequest', guard=None, actions=[]),
        ])
        self.requestPlan = EventPort('requestPlan')
        self.get_directions = EventPort('get_directions')
        self.directions = EventDataPort('directions')
        self.planningCompleted = EventPort('planningCompleted')

class Execute(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForPlan', [
            Transition(source='WaitForPlan', destination='SendCommand', guard='on dispatch executePlan', actions=['-- entry: get_directions; directions?direction; spinConfig!direction;']),
            Transition(source='SendCommand', destination='Finish', guard=None, actions=['-- entry: adaptationCompleted;']),
            Transition(source='Finish', destination='WaitForPlan', guard=None, actions=[]),
        ])
        self.executePlan = EventPort('executePlan')
        self.get_directions = EventPort('get_directions')
        self.directions = EventDataPort('directions')
        self.spinConfig = EventDataPort('spinConfig')
        self.adaptationCompleted = EventPort('adaptationCompleted')

class Knowledge(ThreadStateMachine):
    def __init__(self):
        super().__init__('Ready', [
            Transition(source='Ready', destination='Reply', guard='on dispatch get_directions', actions=['-- entry: directions!currentDirection;']),
            Transition(source='Reply', destination='Ready', guard=None, actions=[]),
        ])
        self.get_directions = EventPort('get_directions')
        self.directions = EventDataPort('directions')
