"""Lower the checked navigation annex subset to the native callback model."""

import re

from robotransform.aadl.legitimate import render_navigation_legitimate
from robotransform.aadl.model import (
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    ConditionGuard,
    Receive,
    Send,
    sequence_payload_classifier,
)
from robotransform.aadl.navigation import render_navigation_thread

CONFIG = {
    "slidingWindowSize": 3,
    "maxScanRange": 12.0,
    "occlusionThreshold": 0.5,
    "occlusionSensitivity": 0.0,
    "replanningSensitivity": 0.0,
    "behindRobotMask": [],
    "PI": 3.141592653589793,
}


def lower_navigation(package, aadl_source=None):
    """Use the same recognised projection for AADL and Python navigation nodes."""
    if aadl_source is None:
        aadl_source = (render_navigation_legitimate(package) if package.name == "Adaptation_Legitimate"
                       else render_navigation_thread(package))
    if aadl_source is None:
        return None
    declarations, annex = aadl_source.split("annex behavior_specification {**", 1)
    parameters = {
        name: re.findall(r": (in out|in|out) parameter ", features)
        for name, features in re.findall(r"  subprogram (\w+)\n    features\n(.*?)  end \1;", declarations, re.S)
    }
    routines = dict(re.findall(r"      (\w+): subprogram (\w+);", declarations))
    sections = re.fullmatch(r"\s*variables(.*?)\bstates(.*?)\btransitions(.*?)\*\*\};.*", annex, re.S)
    if sections is None:
        raise ValueError(f"Missing navigation Behaviour Annex sections in {package.name}.")
    variables, states, transitions = sections.groups()
    specification = BehaviorSpecification(
        variables=[BehaviorVariable(name.strip(), classifier.strip())
                   for names, classifier in re.findall(r"([^:;]+): ([^;]+);", variables)
                   for name in names.split(",")],
        states=[BehaviorState(name.strip(), initial="initial" in category.split())
                for names, category in re.findall(r"([^:;]+): ([^;]+);", states)
                for name in names.split(",")],
    )
    specification.initial_state = next(state.name for state in specification.states if state.initial)
    pattern = re.compile(r"\s*(\w+): (\w+) -\[(.*?)\]-> (\w+)(?: \{(.*?)\})?;", re.S)
    offset = 0
    while transitions[offset:].strip():
        match = pattern.match(transitions, offset)
        if match is None:
            raise ValueError(f"Unsupported navigation transition in {package.name}: {transitions[offset:]!r}.")
        name, source_state, guard, destination, actions = match.groups()
        offset = match.end()
        event = guard.removeprefix("on dispatch ")
        condition = (ConditionGuard(dispatch_events=[event]) if event != guard else
                     ConditionGuard(condition=guard) if guard else None)
        body = []
        for index, action in enumerate((actions or "").strip().split(";")):
            if action.strip():
                body.extend(_lower_action(action.strip(), f"navResult_{name}_{index}", routines, parameters))
        specification.transitions.append(BehaviorTransition(source_state, destination, condition, body))
    features = package.public_types[package.name].features
    received = {
        action.target: features[action.port].data_type
        for transition in specification.transitions
        for action in transition.actions
        if isinstance(action, Receive)
    }
    for variable in specification.variables:
        payload = received.get(variable.name)
        if sequence_payload_classifier(payload) == variable.data_type:
            variable.data_type = payload
    bindings = tuple((name, re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()) for name in routines.values())
    return specification, bindings


def _lower_action(action, result, routines, parameters):
    if ":=" in action:
        target, expression = action.split(":=", 1)
        return [Assignment(target.strip(), expression.strip())]
    if match := re.fullmatch(r"(\w+)\?\((\w+)\)", action):
        return [Receive(*match.groups())]
    match = re.fullmatch(r"(\w+)!(?:\(([^()]*)\))?", action)
    if match is None:
        raise ValueError(f"Unsupported navigation annex action: {action!r}.")
    name, arguments = match.groups()
    if name not in routines:
        return [Send(name, arguments)]
    routine = routines[name]
    pairs = list(zip(parameters[routine], [arg.strip() for arg in (arguments or "").split(",") if arg.strip()],
                     strict=True))
    inputs = [arg for direction, arg in pairs if direction != "out"]
    outputs = [arg for direction, arg in pairs if direction != "in"]
    call = f"{routine}({', '.join(inputs)})"
    if len(outputs) == 1:
        return [Assignment(outputs[0], call)]
    if len(outputs) < 2:
        raise ValueError(f"Navigation computation {routine} must return at least one value.")
    return [Assignment(result, call), *(Assignment(target, f"{result}[{number}]")
                                        for number, target in enumerate(outputs, 1))]
