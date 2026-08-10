from __future__ import annotations

from robotransform.aadl import AADLPackage, BehaviorSpecification


def _quote(value: object) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{text}"'


def _state_path(state: object) -> tuple[str, ...]:
    trace = getattr(state, "trace", {})
    return tuple(trace.get("robochart_path", (getattr(state, "name", "state"),)))


def _state_line(state: object, indent: str) -> str:
    attributes = [f"label={_quote(state.name)}", "style=filled"]
    if state.final:
        attributes.extend(("shape=doublecircle", "fillcolor=mistyrose"))
    elif state.initial:
        attributes.append("fillcolor=palegreen")
    elif int(state.trace.get("nesting_depth", 0)) > 0:
        attributes.append("fillcolor=aliceblue")
    else:
        attributes.append("fillcolor=white")
    path = _state_path(state)
    depth = state.trace.get("nesting_depth", 0)
    source = state.trace.get("source_file")
    line = state.trace.get("source_line")
    location = f"; source: {source}:{line}" if source and line else ""
    tooltip = f"RoboChart path: {'/'.join(path)}; depth: {depth}{location}"
    attributes.append(f"tooltip={_quote(tooltip)}")
    return f"{indent}{_quote(state.name)} [{', '.join(attributes)}];"


def _render_state_group(
    lines: list[str],
    states: list[object],
    parent_path: tuple[str, ...],
    indent: str,
) -> None:
    direct_states = [state for state in states if _state_path(state)[:-1] == parent_path]
    for state in direct_states:
        lines.append(_state_line(state, indent))

    child_paths = sorted({
        _state_path(state)[:len(parent_path) + 1]
        for state in states
        if len(_state_path(state)) > len(parent_path) + 1
    })
    for child_path in child_paths:
        cluster_id = "cluster_" + "__".join(child_path)
        lines.extend((
            f"{indent}subgraph {_quote(cluster_id)} {{",
            f"{indent}  label={_quote('Nested in ' + '/'.join(child_path))};",
            f"{indent}  color=lightsteelblue;",
            f"{indent}  style=rounded;",
        ))
        _render_state_group(lines, states, child_path, indent + "  ")
        lines.append(f"{indent}}}")


def behavior_to_dot(name: str, behavior: BehaviorSpecification) -> str:
    """Render one Behavior Annex state machine as Graphviz DOT."""
    lines = [
        f"digraph {_quote(name)} {{",
        "  rankdir=LR;",
        "  graph [fontname=Helvetica, labelloc=t];",
        "  node [shape=ellipse, fontname=Helvetica];",
        "  edge [fontname=Helvetica, fontsize=10];",
    ]
    initial_state = behavior.initial_state or next(
        (state.name for state in behavior.states if state.initial),
        None,
    )
    if initial_state:
        start_node = _quote("__start")
        lines.extend((
            f"  {start_node} [shape=point, label=\"\"];",
            f"  {start_node} -> {_quote(initial_state)};",
        ))

    _render_state_group(lines, list(behavior.states), (), "  ")

    for index, transition in enumerate(behavior.transitions):
        label = f"t{index}"
        if transition.guard and transition.guard.expression:
            label += f": {transition.guard.expression}"
        attributes = [f"label={_quote(label)}"]
        if transition.trace:
            source_depth = transition.trace.get("source_depth", 0)
            target_depth = transition.trace.get("target_depth", 0)
            exited = transition.trace.get("exited_states", [])
            entered = transition.trace.get("entered_states", [])
            tooltip = (
                f"depth {source_depth} -> {target_depth}; "
                f"exit: {exited or 'none'}; enter: {entered or 'none'}"
            )
            attributes.append(f"tooltip={_quote(tooltip)}")
        lines.append(
            f"  {_quote(transition.source)} -> {_quote(transition.destination)} "
            f"[{', '.join(attributes)}];"
        )
    lines.append("}")
    return "\n".join(lines) + "\n"


def generate_dot_from_aadl(packages: list[AADLPackage]) -> dict[str, str]:
    """Generate one DOT file for every AADL implementation with behavior."""
    output: dict[str, str] = {}
    for package in packages:
        for implementation in package.public_implementations.values():
            if implementation.behavior is None:
                continue
            stem = implementation.name.replace(".", "_")
            filename = f"{package.name}_{stem}.dot"
            qualified_name = f"{package.name}::{implementation.name}"
            output[filename] = behavior_to_dot(qualified_name, implementation.behavior)
    return output
