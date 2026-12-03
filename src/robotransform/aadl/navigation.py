"""OSATE-compatible Behaviour Annex exports for three navigation machines.

Each lowering is tied to the recognised RoboChart behaviour. Algorithms over
unbounded collections are exposed through typed subprogram interfaces.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict

from .model import AADLPackage, Receive, sequence_payload_classifier


def _semantics(value):
    if isinstance(value, list):
        return [_semantics(item) for item in value]
    if isinstance(value, dict):
        # Keep transition sources. An action's source is display metadata.
        ignored = {"trace", "text"}
        if "destination" not in value:
            ignored.add("source")
        # Empty fields added to the interchange model carry no new behavior.
        optional = {"operations", "initial_actions"}
        return {key: _semantics(item) for key, item in value.items()
                if key not in ignored and (key not in optional or item)}
    return value


def _fingerprint(package: AADLPackage) -> str:
    data = json.dumps(_semantics(asdict(package)), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def _render_subprogram(name, parameters, contract):
    content = [f"  -- {contract}", f"  subprogram {name}", "    features"]
    for feature, direction, classifier in parameters:
        content.append(f"      {feature}: {direction} parameter {classifier};")
    return "\n".join([*content, f"  end {name};"])


def render_navigation_thread(package: AADLPackage) -> str | None:
    profile = _PROFILES.get(package.name)
    if profile is None:
        return None
    expected, extra_types, subprograms, behaviour = profile
    if _fingerprint(package) != expected:
        return None
    name = package.name
    declarations = []
    declarations.extend(f"  data {item}\n  end {item};" for item in extra_types)
    declarations.extend(_render_subprogram(kind, parameters, contract)
                        for _, kind, parameters, contract in subprograms)
    for classifier in package.public_types.values():
        declaration = classifier.to_aadl("  ")
        if classifier.name == name:
            declaration = declaration.removesuffix(f"  end {name};") + (
                f"    properties\n      Dispatch_Protocol => Aperiodic;\n  end {name};"
            )
        declarations.append(declaration)
    declarations.append(f"  thread implementation {name}.impl")
    if subprograms:
        declarations.append("    subcomponents")
    if behaviour is None:
        behaviour = _knowledge_behaviour(package)
    declarations.extend(f"      {instance}: subprogram {kind};" for instance, kind, _, _ in subprograms)
    declarations.extend([behaviour.rstrip(), f"  end {name}.impl;", f"end {name};"])
    body = "\n".join(declarations)
    imports = [item for item in package.with_packages if f"{item}::" in body]
    header = [f"package {name}", "public"]
    if imports:
        header.append(f"  with {', '.join(imports)};")
    return "\n".join([*header, body])


_SCAN = "messages::LaserScan"
_SCAN_HISTORY = "messages::LaserScanHistory"
_MASK = "messages::BoolLidarMask"
_MASK_HISTORY = "messages::BoolLidarMaskHistory"
_DIRECTIONS = "messages::SpinConfig"
_PROBABILITY_MASK = "messages::ProbLidarMask"
_BOOLEAN = "Base_Types::Boolean"
_NATURAL = "Base_Types::Natural"
_REAL = "Base_Types::Float"

_MONITOR = (
    ("appendScan", "AppendScan", (
        ("scanValue", "in", _SCAN), ("history", "in out", _SCAN_HISTORY),
    ), "Append the received scan using the bounded history concatenation operation."),
)

_MONITOR_BEHAVIOUR = """
    annex behavior_specification {**
      variables
        scanValue: messages::LaserScan;
        history: messages::LaserScanHistory;
      states
        Initialise: initial state;
        ReadInput, WaitForHistory: complete state;
      transitions
        startMonitor: Initialise -[]-> ReadInput;
        requestHistory: ReadInput -[on dispatch laserScan]-> WaitForHistory {
          laserScan?(scanValue); get_laserScans!
        };
        recordAndSend: WaitForHistory -[on dispatch laserScans]-> ReadInput {
          laserScans?(history); appendScan!(scanValue, history);
          set_laserScans!(history); processedData!(scanValue)
        };
    **};
"""

_ANALYSE = (
    ("loadConfiguration", "LoadAnalysisConfiguration", (
        ("window", "out", "ProbabilityWindow"), ("windowSize", "out", _NATURAL),
        ("threshold", "out", _REAL), ("sensitivity", "out", _REAL),
        ("replanningSensitivity", "out", _REAL), ("behindRobotMask", "out", _MASK),
    ), "Supply the configured thresholds, mask and initial sliding window."),
    ("appendSample", "AppendProbabilitySample", (
        ("scanValue", "in", _SCAN), ("window", "in out", "ProbabilityWindow"), ("sampleCount", "out", _NATURAL),
    ), "Convert the scan to a probability mask, append it, and return the new window length."),
    ("fullWindow", "CalculateFullWindowMask", (
        ("window", "in out", "ProbabilityWindow"), ("probabilityMask", "out", _PROBABILITY_MASK),
    ), "Compute the full-window probability mask and drop the last window entry as in the source model."),
    ("partialWindow", "CalculatePartialWindowMask", (
        ("window", "in", "ProbabilityWindow"), ("probabilityMask", "out", _PROBABILITY_MASK),
    ), "Sum and average the probability masks in the partial window."),
    ("filterMask", "FilterProbabilityMask", (
        ("probabilityMask", "in", _PROBABILITY_MASK), ("threshold", "in", _REAL),
        ("sensitivity", "in", _REAL), ("behindRobotMask", "in", _MASK), ("lidarMask", "out", _MASK),
    ), "Threshold, rotate and weaken the probability mask, then include the mask behind the robot."),
    ("appendMask", "AppendLidarMask", (
        ("lidarMask", "in", _MASK), ("history", "in out", _MASK_HISTORY),
    ), "Append the filtered mask using the bounded history concatenation operation."),
    ("detectAnomaly", "DetectAnomaly", (
        ("lidarMask", "in", _MASK), ("plannedMask", "in", _MASK),
        ("replanningSensitivity", "in", _REAL), ("awaitingAdaptation", "in", _BOOLEAN),
        ("anomalyDetected", "out", _BOOLEAN),
    ), "Check mask distance against the replanning threshold when no adaptation is pending."),
)

_ANALYSE_BEHAVIOUR = """
    annex behavior_specification {**
      variables
        scanValue: messages::LaserScan;
        window: ProbabilityWindow;
        sampleCount, windowSize: Base_Types::Natural;
        threshold, sensitivity, replanningSensitivity: Base_Types::Float;
        probabilityMask: messages::ProbLidarMask;
        behindRobotMask, lidarMask, plannedMask: messages::BoolLidarMask;
        history: messages::BoolLidarMaskHistory;
        awaitingAdaptation, anomalyDetected: Base_Types::Boolean;
      states
        Initialise: initial state;
        WaitForData, WaitForHistory, WaitForPlannedMask: complete state;
        WindowUpdated, MaskCalculated, AnalysisComplete: state;
      transitions
        startAnalysis: Initialise -[]-> WaitForData {
          awaitingAdaptation := false;
          loadConfiguration!(window, windowSize, threshold, sensitivity, replanningSensitivity, behindRobotMask)
        };
        completeAdaptation: WaitForData -[on dispatch adaptationCompleted]-> WaitForData {
          awaitingAdaptation := false
        };
        updateWindow: WaitForData -[on dispatch processedData]-> WindowUpdated {
          processedData?(scanValue); appendSample!(scanValue, window, sampleCount)
        };
        useFullWindow: WindowUpdated -[sampleCount > windowSize]-> MaskCalculated {
          fullWindow!(window, probabilityMask)
        };
        usePartialWindow: WindowUpdated -[sampleCount <= windowSize]-> MaskCalculated {
          partialWindow!(window, probabilityMask)
        };
        requestHistory: MaskCalculated -[]-> WaitForHistory {
          filterMask!(probabilityMask, threshold, sensitivity, behindRobotMask, lidarMask); get_lidarMasks!
        };
        recordMask: WaitForHistory -[on dispatch lidarMasks]-> WaitForPlannedMask {
          lidarMasks?(history); appendMask!(lidarMask, history); set_lidarMasks!(history); get_plannedLidarMask!
        };
        assessMask: WaitForPlannedMask -[on dispatch plannedLidarMask]-> AnalysisComplete {
          plannedLidarMask?(plannedMask);
          detectAnomaly!(lidarMask, plannedMask, replanningSensitivity, awaitingAdaptation, anomalyDetected)
        };
        signalAnomaly: AnalysisComplete -[anomalyDetected]-> WaitForData {
          set_plannedLidarMask!(lidarMask); anomalyFound!; awaitingAdaptation := true
        };
        noAnomaly: AnalysisComplete -[not anomalyDetected]-> WaitForData;
    **};
"""

_PLAN = (
    ("loadConfiguration", "LoadPlanningConfiguration", (
        ("piValue", "out", _REAL),
    ), "Load the PI constant configured for the planning machine."),
    ("measure", "MeasureRotation", (
        ("mask", "in", _MASK), ("piValue", "in", _REAL),
        ("minRotation", "out", _REAL), ("maxRotation", "out", _REAL),
    ), "Apply the positive and negative mask sweeps to obtain the rotation limits."),
    ("makeDirections", "MakeDirections", (
        ("minRotation", "in", _REAL), ("maxRotation", "in", _REAL), ("piValue", "in", _REAL),
        ("directionsValue", "out", _DIRECTIONS),
    ), "Select the empty, positive, negative, full, positive-first or negative-first plan with period eight."),
    ("makeFullSpin", "MakeFullSpin", (
        ("piValue", "in", _REAL), ("directionsValue", "out", _DIRECTIONS),
    ), "Create the single positive two-PI spin command with period eight."),
)

_PLAN_BEHAVIOUR = """
    annex behavior_specification {**
      variables
        piValue, minRotation, maxRotation: Base_Types::Float;
        mask: messages::BoolLidarMask;
        directionsValue: messages::SpinConfig;
      states
        Initialise: initial state;
        WaitForSignal, WaitForMask, WaitForVerification: complete state;
        PlanMade: state;
      transitions
        startPlanner: Initialise -[]-> WaitForSignal {
          loadConfiguration!(piValue)
        };
        requestMask: WaitForSignal -[on dispatch requestPlan]-> WaitForMask {
          get_plannedLidarMask!
        };
        requestReplacement: WaitForVerification -[on dispatch requestPlan]-> WaitForMask {
          get_plannedLidarMask!
        };
        calculatePlan: WaitForMask -[on dispatch plannedLidarMask]-> PlanMade {
          plannedLidarMask?(mask); measure!(mask, piValue, minRotation, maxRotation);
          makeDirections!(minRotation, maxRotation, piValue, directionsValue); set_directions!(directionsValue)
        };
        replaceRejected: WaitForVerification -[on dispatch planRejected]-> PlanMade {
          makeFullSpin!(piValue, directionsValue); set_directions!(directionsValue)
        };
        signalCompletion: PlanMade -[]-> WaitForVerification { planningCompleted! };
    **};
"""

_EXECUTE_BEHAVIOUR = """
    annex behavior_specification {**
      variables
        directions_var: messages::SpinConfig;
      states
        Initialise: initial state;
        WaitForSignal, SendOutputs: complete state;
        FinishAdaptation: state;
      transitions
        startExecute: Initialise -[]-> WaitForSignal;
        requestDirections: WaitForSignal -[on dispatch executePlan]-> SendOutputs { get_directions! };
        sendDirections: SendOutputs -[on dispatch directions]-> FinishAdaptation {
          directions?(directions_var); spinConfig!(directions_var); adaptationCompleted!
        };
        finishExecute: FinishAdaptation -[]-> WaitForSignal;
    **};
"""


def _knowledge_behaviour(package):
    classifier = package.public_types[package.name]
    behaviour = package.public_implementations[f"{package.name}.impl"].behavior
    variables = {}
    transitions = []
    for index, transition in enumerate(behaviour.transitions):
        action, = transition.actions
        port = classifier.features[action.port]
        variable = getattr(action, "target", None) or action.value
        variables.setdefault(variable, sequence_payload_classifier(port.data_type) or port.data_type)
        operation = "?" if isinstance(action, Receive) else "!"
        dispatch, = transition.guard.dispatch_events
        transitions.append(
            f"        t{index}: Knowledge -[on dispatch {dispatch}]-> Knowledge "
            f"{{ {action.port}{operation}({variable}) }};"
        )
    return "\n".join([
        "    annex behavior_specification {**", "      variables",
        *(f"        {name}: {classifier};" for name, classifier in variables.items()),
        "      states", "        Knowledge: initial complete state;", "      transitions",
        *transitions, "    **};",
    ])


# Fingerprints include the structured actions, guards, interface and local types.
# A changed source model keeps the normal projection rather than reusing a recipe
# whose computation contracts may no longer represent its behaviour.
_PROFILES = {
    "Adaptation_Execute": (
        "f2c6f5d08acd13a7b2e1c8cdc6295a84adebb690d25e34b32602cfd98d927a41",
        (), (), _EXECUTE_BEHAVIOUR,
    ),
    "Adaptation_Knowledge": (
        "e2b42d43f311587e403bc33465ca5b144b025f0a579de769742502792196d312",
        (), (), None,
    ),
    "Adaptation_Analyse": (
        "ee500d67f121a5fd3137c17371473d076cd46e5db8af41628243f5c973521291",
        ("ProbabilityWindow",), _ANALYSE, _ANALYSE_BEHAVIOUR,
    ),
    "Adaptation_Monitor": (
        "9c2b50ee38a61ed5e8183d20622cfcf929d5917900a35c9fc8a22fee933902f9",
        (), _MONITOR, _MONITOR_BEHAVIOUR,
    ),
    "Adaptation_Plan": (
        "46ad98938fc98605b031c5d6a9db54eabd75d580dee442b30002b9ab16d80a02",
        (), _PLAN, _PLAN_BEHAVIOUR,
    ),
}
