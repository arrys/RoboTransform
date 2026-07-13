from __future__ import annotations

from dataclasses import dataclass
from runtime import ActionSpec, EventDataPort, EventPort, GuardSpec, Process, System, ThreadStateMachine, Transition


@dataclass
class LaserScan:
    range: float

@dataclass
class SpinConfig:
    linear: float
    angular: float

@dataclass
class Direction:
    linear: float
    angular: float

class TurtlebotAdaptation(Process):
    def __init__(self):
        super().__init__()
        self.laserScan = EventDataPort('laserScan')
        self.spinConfig = EventDataPort('spinConfig')
        self.monitor = Monitor()
        self.analyse = Analyse()
        self.plan = Plan()
        self.execute = Execute()
        self.knowledge = Knowledge()
        self.monitor.laserScan = self.laserScan
        self.analyse.processedData = self.monitor.processedData
        self.plan.requestPlan = self.analyse.anomalyFound
        self.execute.executePlan = self.plan.planningCompleted
        self.analyse.adaptationCompleted = self.execute.adaptationCompleted
        self.spinConfig = self.execute.spinConfig
        self.knowledge.get_directions = self.plan.get_directions
        self.plan.directions = self.knowledge.directions
        self.knowledge.get_directions = self.execute.get_directions
        self.execute.directions = self.knowledge.directions

class Monitor(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForScan', [
            Transition(source='WaitForScan', destination='PublishData', guard=GuardSpec(expression='on dispatch laserScan', kind='dispatch', parts=['on dispatch laserScan']), actions=[ActionSpec(text='-- entry: processedData!scan;', kind='comment', source='processedData!scan')]),
            Transition(source='PublishData', destination='WaitForScan', guard=None, actions=[]),
        ])
        self.laserScan = EventDataPort('laserScan')
        self.processedData = EventDataPort('processedData')

class Analyse(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForData', [
            Transition(source='WaitForData', destination='AnalyseScan', guard=GuardSpec(expression='on dispatch processedData', kind='dispatch', parts=['on dispatch processedData']), actions=[]),
            Transition(source='AnalyseScan', destination='ReportAnomaly', guard=None, actions=[ActionSpec(text='-- entry: anomalyFound;', kind='comment', source='anomalyFound')]),
            Transition(source='ReportAnomaly', destination='WaitForData', guard=None, actions=[]),
            Transition(source='WaitForData', destination='WaitForData', guard=GuardSpec(expression='on dispatch adaptationCompleted', kind='dispatch', parts=['on dispatch adaptationCompleted']), actions=[]),
        ])
        self.processedData = EventDataPort('processedData')
        self.anomalyFound = EventPort('anomalyFound')
        self.adaptationCompleted = EventPort('adaptationCompleted')

class Plan(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForRequest', [
            Transition(source='WaitForRequest', destination='BuildPlan', guard=GuardSpec(expression='on dispatch requestPlan', kind='dispatch', parts=['on dispatch requestPlan']), actions=[ActionSpec(text='-- entry: get_directions; directions?nextDirection;', kind='comment', source='get_directions; directions?nextDirection')]),
            Transition(source='BuildPlan', destination='PublishPlan', guard=None, actions=[ActionSpec(text='-- entry: planningCompleted;', kind='comment', source='planningCompleted')]),
            Transition(source='PublishPlan', destination='WaitForRequest', guard=None, actions=[]),
        ])
        self.requestPlan = EventPort('requestPlan')
        self.get_directions = EventPort('get_directions')
        self.directions = EventDataPort('directions')
        self.planningCompleted = EventPort('planningCompleted')

class Execute(ThreadStateMachine):
    def __init__(self):
        super().__init__('WaitForPlan', [
            Transition(source='WaitForPlan', destination='SendCommand', guard=GuardSpec(expression='on dispatch executePlan', kind='dispatch', parts=['on dispatch executePlan']), actions=[ActionSpec(text='-- entry: get_directions; directions?direction; spinConfig!direction;', kind='comment', source='get_directions; directions?direction; spinConfig!direction')]),
            Transition(source='SendCommand', destination='Finish', guard=None, actions=[ActionSpec(text='-- entry: adaptationCompleted;', kind='comment', source='adaptationCompleted')]),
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
            Transition(source='Ready', destination='Reply', guard=GuardSpec(expression='on dispatch get_directions', kind='dispatch', parts=['on dispatch get_directions']), actions=[ActionSpec(text='-- entry: directions!currentDirection;', kind='comment', source='directions!currentDirection')]),
            Transition(source='Reply', destination='Ready', guard=None, actions=[]),
        ])
        self.get_directions = EventPort('get_directions')
        self.directions = EventDataPort('directions')
