from __future__ import annotations

from robotransform.aadl.model import (
    AADLPackage,
    ComponentType,
    Port,
    SubprogramAccess,
    TypeReference,
    sequence_payload_classifier,
)


def build_messages_package(packages: list[AADLPackage]) -> AADLPackage:
    """Make message classifiers part of the same portable AADL model.

    RPIO generates messages from AADL data classifiers, separately from process
    behavior. Retain that separation without consulting RoboChart at stage two.
    """
    messages = AADLPackage("messages")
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
            if package.name not in messages.with_packages:
                messages.with_packages.append(package.name)
            messages.public_types[name] = ComponentType(name, "data", extends=f"{package.name}::{name}")
    for name in sorted(collect_message_types(packages) - messages.public_types.keys()):
        messages.public_types[name] = ComponentType(name, "data")
    return messages


def collect_message_types(packages: list[AADLPackage]) -> set[str]:
    names: set[str] = set()
    for package in packages:
        for component_type in package.public_types.values():
            for data_field in component_type.data_fields:
                names.update(_message_type_names(data_field.data_type))
            for feature in component_type.features.values():
                if isinstance(feature, Port):
                    names.update(_message_type_names(feature.data_type))
                    if payload := sequence_payload_classifier(feature.data_type):
                        names.add(payload.split("::")[1])
                elif isinstance(feature, SubprogramAccess):
                    for parameter in feature.parameters:
                        names.update(_message_type_names(parameter.data_type))
        for implementation in package.public_implementations.values():
            if implementation.behavior:
                for variable in implementation.behavior.variables:
                    names.update(_message_type_names(variable.data_type))
            for subcomponent in implementation.subcomponents.values():
                if subcomponent.category != "data":
                    continue
                names.update(_message_type_names(subcomponent.component_type))
    return names


def _message_type_names(type_ref: TypeReference | str | None) -> set[str]:
    """Collect classifiers from every element of a structured type reference."""
    names = set()
    if isinstance(type_ref, TypeReference):
        for element in [type_ref.element_type, *type_ref.element_types]:
            names.update(_message_type_names(element))
    name = message_type_name(type_ref)
    if name:
        names.add(name)
    return names


def message_type_name(type_ref: TypeReference | str | None) -> str | None:
    if isinstance(type_ref, TypeReference):
        type_ref = str(type_ref)
    if not type_ref or "::" not in type_ref:
        return None
    package_name, name = type_ref.split("::", 1)
    if package_name != "messages":
        return None
    return name
