from __future__ import annotations

from robotransform.aadl import AADLPackage, ComponentType, Port
from robotransform.concepts import Package
from robotransform.utils import get_template


def build_messages_package(packages: list[AADLPackage]) -> AADLPackage:
    """Make message classifiers part of the same portable AADL model.

    RPIO generates messages from AADL data classifiers, separately from process
    behavior. Retain that separation without consulting RoboChart at stage two.
    """
    messages = AADLPackage("messages", with_packages=["Base_Types"])
    definitions = {}
    for package in packages:
        if package.name == "messages":
            raise ValueError("The package name 'messages' is reserved for generated message classifiers.")
        for name, data_type in package.public_types.items():
            if data_type.category != "data":
                continue
            previous = definitions.get(name)
            if previous is not None and previous != data_type:
                raise ValueError(f"Conflicting message classifier {name!r} in AADL packages.")
            definitions[name] = data_type
            messages.public_types[name] = ComponentType(name, "data", extends=f"{package.name}::{name}")
    for name in sorted(collect_message_types(packages) - messages.public_types.keys()):
        messages.public_types[name] = ComponentType(name, "data")
    return messages


def render_messages(robo_packages: list[Package], aadl_packages: list[AADLPackage]) -> str:
    used_types = collect_message_types(aadl_packages)
    defined_types = collect_defined_message_types(robo_packages)
    extra_types = sorted(used_types - defined_types)
    template = get_template("messages")
    return template.render(packages=robo_packages, extra_types=extra_types)


def collect_message_types(packages: list[AADLPackage]) -> set[str]:
    names: set[str] = set()
    for package in packages:
        for component_type in package.public_types.values():
            for feature in component_type.features.values():
                if isinstance(feature, Port):
                    msg_name = message_type_name(feature.data_type)
                    if msg_name:
                        names.add(msg_name)
        for implementation in package.public_implementations.values():
            if implementation.behavior:
                for variable in implementation.behavior.variables:
                    msg_name = message_type_name(variable.data_type)
                    if msg_name:
                        names.add(msg_name)
            for subcomponent in implementation.subcomponents.values():
                if subcomponent.category != "data":
                    continue
                msg_name = message_type_name(subcomponent.component_type)
                if msg_name:
                    names.add(msg_name)
    return names


def collect_defined_message_types(robo_packages: list[Package]) -> set[str]:
    names: set[str] = set()
    for package in robo_packages:
        for record in getattr(package, "types", []):
            names.add(str(getattr(record, "name", "")))
    return names


def message_type_name(type_ref: str | None) -> str | None:
    if not type_ref or "::" not in type_ref:
        return None
    package_name, name = type_ref.split("::", 1)
    if package_name != "messages":
        return None
    return name
