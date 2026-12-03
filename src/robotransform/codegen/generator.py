"""Compile models to ordinary rpclpy nodes. No execution adapter is deployed."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import replace
from importlib.resources import files

from robotransform.aadl.model import (
    Port,
    TypeReference,
)
from robotransform.codegen.names import _frame, _module_name, _validate_identifiers
from robotransform.codegen.names import _python_identifier as _id
from robotransform.codegen.navigation import CONFIG as NAVIGATION_CONFIG
from robotransform.codegen.navigation import lower_navigation
from robotransform.codegen.node import NodeCompiler
from robotransform.codegen.types import _PRIMITIVE_TYPES, _render_data_type, _resolve_external_type


def _implementation(package, classifier, selection=None):
    candidates = [item for item in (*package.public_implementations.values(), *package.private_implementations.values())
                  if item.type_name == classifier.name and item.category == classifier.category]
    if selection is not None:
        expected = classifier.name + '.' + selection
        candidates = [item for item in candidates if item.name == expected]
        if not candidates:
            raise ValueError(f"rpclpy: missing implementation {package.name}::{expected}.")
    if len(candidates) > 1:
        raise ValueError(f"rpclpy: ambiguous implementation for {package.name}::{classifier.name}; "
                         "select an implementation explicitly.")
    return candidates[0] if candidates else None


def _payload_type(known, package, reference):
    if isinstance(reference, TypeReference) and reference.collection_kind:
        elements = reference.element_types or [reference.element_type or reference.name]
        return (reference.collection_kind, tuple(reference.dimensions or ()),
                tuple(_payload_type(known, package, item) for item in elements))
    if reference is None:
        return None
    resolved = _resolve_external_type(known, reference, "data", package)
    if resolved:
        owner, classifier = resolved
        if classifier.extends in _PRIMITIVE_TYPES:
            return classifier.extends
        return f"{owner.name}::{classifier.name}"
    return str(reference)


def generate(packages, options, *, aadl_sources=None):
    operation_catalog = {f"{package.name}::{name}": body for package in packages
                         for name, body in package.operations.items()}
    known = defaultdict(list)
    classifiers = {}
    for package in packages:
        duplicates = package.public_types.keys() & package.private_types.keys()
        if duplicates:
            raise ValueError(f"rpclpy: duplicate public/private classifiers in {package.name}: {sorted(duplicates)}.")
        classifiers[package.name] = package.public_types | package.private_types
        _validate_identifiers([item.name for item in classifiers[package.name].values()], package.name + ' classifiers')
        for name, classifier in classifiers[package.name].items():
            context = package.name + '::' + classifier.name
            _validate_identifiers(classifier.features, context + ' features')
            _validate_identifiers([item.name for item in classifier.data_fields], context + ' fields')
            if classifier.extends and (classifier.category != 'data' or classifier.data_fields):
                raise ValueError(f"rpclpy: unsupported classifier inheritance at {package.name}::{classifier.name}; "
                                 "only data aliases without added fields are supported.")
            known[(name, classifier.category)].append((package, classifier))
    output = {"nodes/__init__.py": "", "rpio_expressions.py": files("robotransform.expressions").joinpath("helpers.py").read_text(encoding="utf-8")}
    if options.fully_generated:
        output["rpio_timing.py"] = files("robotransform.codegen").joinpath("timing.py").read_text(encoding="utf-8")
    aadl_sources = aadl_sources or {}
    navigation = {
        package.name: projection
        for package in packages
        if (projection := lower_navigation(package, aadl_sources.get(package.name)))
    }
    if navigation:
        output["rpio_navigation.py"] = files("robotransform.codegen").joinpath("navigation_subprograms.py").read_text(encoding="utf-8")
    data_names = {}
    for package in packages:
        module = _module_name(package.name)
        if (module in {'main', 'nodes', 'rpio_expressions', 'rpio_knowledge'}
                or (navigation and module == 'rpio_navigation') or (options.fully_generated and module == 'rpio_timing')):
            raise ValueError(f"rpclpy: reserved generated module name {module!r}.")
        aliases = []
        type_imports = {}
        used_names = {_id(name) for name in classifiers[package.name]}
        dataclasses_alias = '_rc_dataclasses'
        while dataclasses_alias in used_names:
            dataclasses_alias += '_'
        used_names.add(dataclasses_alias)
        builtins_alias = '_rc_builtins'
        while builtins_alias in used_names:
            builtins_alias += '_'
        used_names.add(builtins_alias)
        lines = ["from __future__ import annotations", f"import dataclasses as {dataclasses_alias}",
                 f"import builtins as {builtins_alias}", ""]

        def resolve_field_type(reference, package=package, type_imports=type_imports, used_names=used_names):
            local = classifiers[package.name].get(reference)
            if local is not None and local.category == 'data':
                return _id(local.name)
            resolved = _resolve_external_type(known, reference, 'data', package)
            if resolved is None:
                return _id(reference.split('::')[-1])
            owner, data_type = resolved
            if owner is package:
                return _id(data_type.name)
            owner_module = _module_name(owner.name)
            if owner_module not in type_imports:
                alias = '_rc_' + owner_module
                while alias in used_names:
                    alias += '_'
                used_names.add(alias)
                type_imports[owner_module] = alias
            return type_imports[owner_module] + '.' + _id(data_type.name)

        for classifier in classifiers[package.name].values():
            if classifier.category == "data":
                if classifier.extends and not classifier.data_fields:
                    base = _resolve_external_type(known, classifier.extends, "data", package)
                    terminal = base[1].extends if base else classifier.extends
                    if terminal and terminal not in _PRIMITIVE_TYPES and (base is None or not base[1].data_fields):
                        raise ValueError(f"rpclpy: unresolved data base {terminal!r} for {package.name}::{classifier.name}.")
                    if terminal in _PRIMITIVE_TYPES:
                        aliases.append(f"{_id(classifier.name)} = {builtins_alias}.{_PRIMITIVE_TYPES[terminal]}")
                    elif base and base[0] is not package:
                        aliases.append(f"from {_module_name(base[0].name)} import {_id(base[1].name)} as {_id(classifier.name)}")
                    elif base and base[1].name != classifier.name:
                        aliases.append(f"{_id(classifier.name)} = {_id(base[1].name)}")
                    else:
                        lines.extend(_render_data_type(classifier, resolve_field_type, dataclasses_alias + '.dataclass', builtins_alias + '.'))
                else:
                    lines.extend(_render_data_type(classifier, resolve_field_type, dataclasses_alias + '.dataclass', builtins_alias + '.'))
                lines.append("")
                data_names[(package.name, classifier.name)] = f"{module}.{_id(classifier.name)}"
        # Define the classes first so records in different modules can refer to each other.
        imports = [f'import {name} as {alias}' for name, alias in type_imports.items()]
        output[module + ".py"] = "\n".join([*lines, *aliases, *imports]) + "\n"
    contained = set()
    for package in packages:
        for impl in (*package.public_implementations.values(), *package.private_implementations.values()):
            for child in impl.subcomponents.values():
                resolved = _resolve_external_type(known, child.component_type, child.category, package)
                if resolved:
                    contained.add((resolved[0].name, resolved[1].name, child.category))
    candidates = [(package, classifier) for package in packages for classifier in package.public_types.values()
                  if classifier.category in {"system", "process", "thread"}
                  and (package.name, classifier.name, classifier.category) not in contained]
    roots = [item for item in candidates if item[1].category == "system"]
    roots = roots or [item for item in candidates if item[1].category == "process"] or candidates
    instances, ports, edges = {}, {}, defaultdict(set)

    def visit(package, classifier, path, ancestors, selection=None):
        implementation = _implementation(package, classifier, selection)
        key = package.name, classifier.name, implementation.name if implementation else None
        if key in ancestors:
            raise ValueError(f"rpclpy: recursive component architecture at {path}.")
        instances[path] = package, classifier, implementation
        for name, feature in classifier.features.items():
            if isinstance(feature, Port):
                ports[(path, name)] = package, classifier, feature
        if implementation:
            for name, child in implementation.subcomponents.items():
                resolved = _resolve_external_type(known, child.component_type, child.category, package)
                if not resolved:
                    raise ValueError(f"rpclpy: unresolved {child.category} {child.component_type!r} at {path}.{name}.")
                visit(*resolved, path + "." + name, [*ancestors, key], child.component_implementation)
            for connection in implementation.connections:
                def endpoint(value):
                    if isinstance(value, str):
                        if '.' in value:
                            component, feature = value.split('.', 1)
                            return path + '.' + component, feature
                        return path, value
                    return (path + "." + value.component if value.component else path, value.feature)
                source, target = endpoint(connection.source), endpoint(connection.destination)
                context = f"{path}.{connection.name} ({source[0]}.{source[1]} -> {target[0]}.{target[1]})"
                if source not in ports or target not in ports:
                    raise ValueError(f"rpclpy: unresolved connection endpoint at {context}.")
                source_package, _, source_port = ports[source]
                target_package, _, target_port = ports[target]
                source_direction = "in" if source[0] == path else "out"
                target_direction = "out" if target[0] == path else "in"
                if (source_port.direction not in {source_direction, "in out"}
                        or target_port.direction not in {target_direction, "in out"}
                        or (connection.bidirectional and (source_port.direction != "in out"
                                                          or target_port.direction != "in out"))):
                    raise ValueError(f"rpclpy: incompatible port directions at {context}.")
                if (source_port.port_category != target_port.port_category
                        or _payload_type(known, source_package, source_port.data_type)
                        != _payload_type(known, target_package, target_port.data_type)):
                    raise ValueError(f"rpclpy: incompatible port payloads at {context}.")
                edges[source].add(target)
                if connection.bidirectional:
                    edges[target].add(source)

    for package, classifier in roots:
        visit(package, classifier, _module_name(package.name) + "." + _id(classifier.name), [])
    namespace = "robotransform"
    config = {}
    knowledge_classes = set()
    launcher = ["import json", "import time", "from pathlib import Path", "from rpclpy.node import Node"]
    constructors = []
    for path, (package, classifier, implementation) in instances.items():
        for name in classifier.features:
            if (path, name) in ports:
                knowledge_classes.add(_frame(package, classifier.name, name))
        if classifier.category != "thread":
            continue
        if not implementation or implementation.behavior is None:
            raise ValueError(f"rpclpy: missing behavior implementation at {path}.")
        names = {}
        # Resolve message aliases to their records so they can be used as constructors.
        for name in {name for _, name in data_names}:
            canonical = {}
            candidates = known[(name, "data")]
            local = [item for item in candidates if item[0] is package]
            for owner, candidate in local or candidates:
                resolved = _resolve_external_type(known, owner.name + "::" + candidate.name, "data", package)
                if resolved:
                    canonical[(resolved[0].name, resolved[1].name)] = resolved
            if len(canonical) == 1:
                owner, candidate = next(iter(canonical.values()))
                names[name] = _module_name(owner.name) + "." + _id(candidate.name)
        routines = ()
        if package.name in navigation and classifier.name == package.name:
            behaviour, routines = navigation[package.name]
            implementation = replace(implementation, behavior=behaviour)
        parent = instances.get(path.rpartition(".")[0])
        operation_scope = f"{parent[0].name}::{parent[1].name}" if parent and parent[1].category == "process" else package.name
        compiler = NodeCompiler(package, classifier, implementation, names, options, routines,
                                operation_catalog=operation_catalog, operation_scope=operation_scope)
        bindings = []
        targets = {endpoint for endpoint in ports if endpoint[0] == path}
        for source in ports:
            pending, seen, destinations = [source], set(), []
            while pending:
                current = pending.pop()
                if current in seen:
                    continue
                seen.add(current)
                if current in targets and current != source:
                    destinations.append(current[1])
                pending.extend(edges[current])
            if destinations:
                source_package, source_type, source_port = ports[source]
                bindings.append({"topic": namespace + "/" + source[0] + "/output/" + source[1],
                                 "scope": namespace + "/" + source[0],
                                 "class": _frame(source_package, source_type.name, source[1]),
                                 "payload_optional": source_port.port_category == "event",
                                 "targets": sorted(set(destinations))})
        for name, feature in compiler.ports.items():
            if feature.direction in {"in", "in out"}:
                bindings.append({"topic": namespace + "/" + path + "/input/" + name,
                                 "scope": namespace + "/" + path,
                                 "class": compiler.frame(name), "payload_optional": feature.port_category == "event",
                                 "targets": [name]})
        identifier = _id(path.replace(".", "_"))
        module = "nodes." + identifier.lower()
        class_name = _id(classifier.name)
        filename = module.replace(".", "/") + ".py"
        if filename in output:
            raise ValueError(f"rpclpy: generated node filename collision: {filename}.")
        output[filename] = compiler.render(bindings, class_name)
        knowledge_classes.add(compiler.frame("position", "Control"))
        knowledge_classes.update(compiler.frame(name, "Input") for name in compiler.ports)
        knowledge_classes.update(compiler.frame(name, "Variable") for name in compiler.variables)
        node_config = {
            "Scope": namespace + "/" + path,
            "Logger_Config": {"log_level": "INFO", "logger_type": "terminal", "terminal": {},
                              "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s"},
            "Event_Manager_Config": {"protocol": "redis", "host": "127.0.0.1", "port": 6379},
            "Message_Manager_Config": {"protocol": "redis", "host": "127.0.0.1", "port": 6379},
            "Knowledge_Config": {"knowledge_type": "redis", "host": "127.0.0.1", "port": 6379, "db": 0},
            compiler.port_channel + "In": {"properties": [{"property": {"type": compiler.port_channel,
                                                                        "name": f"input_{index}", **binding}}
                                       for index, binding in enumerate(bindings)]},
            compiler.port_channel + "Out": {"properties": [{"property": {"type": compiler.port_channel, "name": name,
                                         "class": compiler.frame(name),
                                         "topic": namespace + "/" + path + "/output/" + name}}
                                        for name in compiler.ports]},
            "knowledgeIn": {"properties": [{"property": {"type": "data", "name": name,
                                            "class": compiler.frame(name, 'Variable')}}
                                           for name in compiler.variables]},
            "knowledgeOut": {"properties": [{"property": {"type": "data", "name": name,
                                             "class": compiler.frame(name, 'Variable')}}
                                            for name in compiler.variables]},
            "Constants": {},
        }
        if routines:
            node_config["Navigation_Config"] = NAVIGATION_CONFIG
        config[path] = {"module": module, "class": class_name, "config": node_config}
        launcher.append(f"from {module} import {class_name} as {identifier}")
        constructors.append(f"{identifier}(settings[{path!r}]['config'])")
    if not config:
        raise ValueError("rpclpy: no executable nodes were found in the architecture.")
    knowledge = ['"""Named objects serialized by rpclpy.write_knowledge/read_knowledge."""']
    for name in sorted(knowledge_classes):
        knowledge.extend(["", f"class {name}:", f"    name = {name!r}", "",
                          "    def __init__(self, scope=''):", "        self.name = scope + '/' + type(self).name",
                          "        self.value = None", "        self.pending = False",
                          "        self.reserved = False", "        self.reserved_value = None"])
    output["rpio_knowledge.py"] = "\n".join(knowledge) + "\n"
    output["config.json"] = json.dumps(config, indent=2) + "\n"
    launcher.extend(["", "def main():", "    settings = json.loads(Path(__file__).with_name('config.json').read_text())",
                     "    nodes = []", "    try:",
                     *["        nodes.append(" + entry + ")" for entry in constructors],
                     "        for node in nodes:", "            node.register_callbacks()",
                     "            node.initialize()", "        for node in nodes:", "            Node.start(node)",
                     "        for node in nodes:", "            node.begin()", "        while True:",
                     "            time.sleep(1)", "    finally:", "        for node in reversed(nodes):",
                     "            node.shutdown()", "", "if __name__ == '__main__':", "    main()"])
    output["main.py"] = "\n".join(launcher) + "\n"
    output["requirements.txt"] = "rpclpy>=1.0.1\n"
    return output
