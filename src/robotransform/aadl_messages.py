from __future__ import annotations

from robotransform.aadl import AADLPackage, Port
from robotransform.concepts import Package
from robotransform.utils import get_template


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
