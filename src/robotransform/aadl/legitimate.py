"""Behaviour Annex lowering for the navigation example's verification machine."""

from __future__ import annotations

from .model import AADLPackage, Assignment, ConditionGuard, Port, Receive, Send, Sequence, sequence_payload_classifier

_THREAD = "Adaptation_Legitimate"
_APPLY = "PerformVerification__ApplyRotation"
_DONE = "PerformVerification__f0"
_ROTATE = """let currentRotation == (directions_var.commands)[i],
    omega == currentRotation.omega, duration == currentRotation.duration,
    baseAngle == combinedMask.baseAngle, rotationAmount == round((omega * duration) / baseAngle),
    rotations == maskRotations(rotationAmount, combinedMask) @
    foldSeq(andBoolLidarMasks, rotations, combinedMask)"""
_RESULT = r"not foldSeq(lambda x : boolean, y : boolean @ x \/ y, combinedMask.values, false)"


def _normalise(expression: str) -> str:
    return " ".join(expression.split())


def _actions(actions):
    """Use structured actions, ignoring display text and entry annotations."""
    for action in actions:
        if action.deadline is not None:
            yield None
        match action:
            case Sequence(actions=children):
                yield from _actions(children)
            case Assignment(target=target, value=value):
                yield ("assign", target, _normalise(value))
            case Send(port=port, value=value):
                yield ("send", port, value)
            case Receive(port=port, target=target):
                yield ("receive", port, target)
            case _:
                yield None


def _transition_signature(transition):
    guard = transition.guard
    if transition.deadline is not None or transition.resets:
        return None
    if guard is not None and not isinstance(guard, ConditionGuard):
        return None
    return (
        transition.source,
        transition.destination,
        tuple(guard.dispatch_events) if guard else (),
        _normalise(guard.condition or "") if guard else "",
        tuple(_actions(transition.actions)),
    )


def _matches_navigation(behaviour) -> bool:
    # The three computation contracts below are specific to this algorithm.
    # Do not substitute them for another machine with the same classifier name.
    expected = {
        (_APPLY, _APPLY, (), "i <= size(directions_var.commands)",
         (("assign", "combinedMask", _normalise(_ROTATE)), ("assign", "i", "i + 1"))),
        (_APPLY, _DONE, (), "i > size(directions_var.commands)",
         (("assign", "planLegitimated", _RESULT), ("assign", "verificationCompleted", "true"))),
        ("Initialise", "WaitForSignal", (), "", ()),
        ("WaitForSignal", _APPLY, ("verifyPlan",), "",
         (("send", "get_lidarMasks", None), ("receive", "lidarMasks", "lidarMasks_var"),
          ("send", "get_directions", None), ("receive", "directions", "directions_var"),
          ("assign", "verificationCompleted", "false"), ("assign", "i", "1"),
          ("assign", "combinedMask", "last(lidarMasks_var)"))),
        ("PerformVerification", "WaitForSignal", (), "planLegitimated /\\ verificationCompleted",
         (("send", "planAccepted", None),)),
        ("PerformVerification", "WaitForSignal", (), "not planLegitimated /\\ verificationCompleted",
         (("send", "planRejected", None),)),
    }
    return (
        behaviour.initial_state == "Initialise"
        and not behaviour.initial_actions
        and {state.name for state in behaviour.states} == {"Initialise", "WaitForSignal", "PerformVerification", _APPLY, _DONE}
        and all(not state.during_actions and (state.name != "Initialise" or not state.entry_actions)
                for state in behaviour.states)
        and {var.name: str(var.data_type) for var in behaviour.variables} == {
            "combinedMask": "messages::BoolLidarMask",
            "i": "Base_Types::Natural",
            "planLegitimated": "Base_Types::Boolean",
            "verificationCompleted": "Base_Types::Boolean",
        }
        and len(behaviour.transitions) == len(expected)
        and {_transition_signature(item) for item in behaviour.transitions} == expected
    )


def render_navigation_legitimate(package: AADLPackage) -> str | None:
    classifier = package.public_types.get(_THREAD)
    impl = package.public_implementations.get(f"{_THREAD}.impl")
    if (
        classifier is None or classifier.category != "thread"
        or classifier.extends
        or impl is None or impl.behavior is None
        or len(package.public_types) != 1 or len(package.public_implementations) != 1
        or package.private_types or package.private_implementations
        or classifier.modes or impl.modes or impl.subcomponents or impl.connections
        or any(not isinstance(feature, Port) for feature in classifier.features.values())
        or not _matches_navigation(impl.behavior)
    ):
        return None
    expected = {
        "verifyPlan": ("event", ""),
        "get_lidarMasks": ("event", ""),
        "lidarMasks": ("event_data", "messages::BoolLidarMaskHistory"),
        "get_directions": ("event", ""),
        "directions": ("event_data", "messages::SpinConfig"),
        "planAccepted": ("event", ""),
        "planRejected": ("event", ""),
    }
    for name, (category, type_name) in expected.items():
        feature = classifier.features.get(name)
        if (
            feature is None or feature.direction != "in out" or feature.port_category != category
            or (sequence_payload_classifier(feature.data_type) or str(feature.data_type or "")) != type_name
        ):
            return None
    thread = classifier.to_aadl("  ").removesuffix(f"  end {_THREAD};")
    return (
        f"package {package.name}\npublic\n  with {', '.join(package.with_packages)};\n"
        + _SUBPROGRAMS + thread
        + f"    properties\n      Dispatch_Protocol => Aperiodic;\n  end {_THREAD};\n"
        + _IMPLEMENTATION + f"end {package.name};"
    )


_SUBPROGRAMS = """  -- Compute last(masks) and the length of directionsValue.commands.
  subprogram PrepareVerification
    features
      masks: in parameter messages::BoolLidarMaskHistory;
      directionsValue: in parameter messages::SpinConfig;
      combinedMask: out parameter messages::BoolLidarMask;
      rotationCount: out parameter Base_Types::Natural;
  end PrepareVerification;
  -- Rotate the mask using command rotationIndex and conjoin the resulting masks.
  subprogram CombineRotation
    features
      directionsValue: in parameter messages::SpinConfig;
      rotationIndex: in parameter Base_Types::Natural;
      combinedMask: in out parameter messages::BoolLidarMask;
  end CombineRotation;
  -- Accept exactly when no value of combinedMask is true.
  subprogram EvaluateMask
    features
      combinedMask: in parameter messages::BoolLidarMask;
      planLegitimated: out parameter Base_Types::Boolean;
  end EvaluateMask;
"""

_IMPLEMENTATION = """  thread implementation Adaptation_Legitimate.impl
    subcomponents
      prepare: subprogram PrepareVerification;
      combine: subprogram CombineRotation;
      evaluate: subprogram EvaluateMask;
    annex behavior_specification {**
      variables
        lidarMasksValue: messages::BoolLidarMaskHistory;
        directionsValue: messages::SpinConfig;
        combinedMask: messages::BoolLidarMask;
        rotationCount: Base_Types::Natural;
        i: Base_Types::Natural;
        planLegitimated: Base_Types::Boolean;
        verificationCompleted: Base_Types::Boolean;
      states
        Initialise: initial state;
        WaitForSignal, WaitForMasks, WaitForDirections: complete state;
        ApplyRotation, VerificationDone: state;
      transitions
        startVerification: Initialise -[]-> WaitForSignal;
        requestMasks: WaitForSignal -[on dispatch verifyPlan]-> WaitForMasks {
          get_lidarMasks!
        };
        requestDirections: WaitForMasks -[on dispatch lidarMasks]-> WaitForDirections {
          lidarMasks?(lidarMasksValue); get_directions!
        };
        prepareRotation: WaitForDirections -[on dispatch directions]-> ApplyRotation {
          directions?(directionsValue); verificationCompleted := false; i := 1;
          prepare!(lidarMasksValue, directionsValue, combinedMask, rotationCount)
        };
        rotate: ApplyRotation -[i <= rotationCount]-> ApplyRotation {
          combine!(directionsValue, i, combinedMask); i := i + 1
        };
        finish: ApplyRotation -[i > rotationCount]-> VerificationDone {
          evaluate!(combinedMask, planLegitimated); verificationCompleted := true
        };
        acceptPlan: VerificationDone -[planLegitimated and verificationCompleted]-> WaitForSignal {
          planAccepted!
        };
        rejectPlan: VerificationDone -[not planLegitimated and verificationCompleted]-> WaitForSignal {
          planRejected!
        };
    **};
  end Adaptation_Legitimate.impl;
"""
