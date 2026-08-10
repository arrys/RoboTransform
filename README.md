# RoboTransform

Library to perform model-to-model transformations in the context of RoboSAPIENS.

For installation steps follow [the documentation](https://robotransform-0f96de.pages.rys.one/).
We also provide [the reasoning behind certain decisions](-/jobs/artifacts/main/download?job=typst).

## Library usage

All generators accept a path to a root RoboChart `.rct` file. Imports are
loaded from sibling files automatically. The returned dictionaries map output
filenames to generated text; writing files is deliberately left to the caller.

The following helper can be reused for every generator:

```python
from pathlib import Path


def write_files(output_directory: Path, files: dict[str, str]) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    for filename, source in files.items():
        (output_directory / filename).write_text(source, encoding="utf-8")
```

### Generating AADL

Use `generate_aadl_bundle` to generate independently loadable AADL packages
and JSON traceability sidecars. The sidecars map flattened Behavior Annex states
and transitions back to their RoboChart source locations and nesting hierarchy.

```python
from pathlib import Path

from robotransform import generate_aadl_bundle

model = Path("models/navigation/Navigation.rct")
files = generate_aadl_bundle(model)
write_files(Path("generated/aadl"), files)
```

Use `generate_aadl_files(model)` when only `.aadl` files are needed, or
`generate_aadl_trace_files(model)` when only the `.trace.json` sidecars are
needed. Pass `strict_imports=True` to any generator to fail when an imported
RoboChart package cannot be found.

### Generating Python

`generate_python` produces one Python module per converted AADL package plus
the generated runtime module:

```python
from pathlib import Path

from robotransform import generate_python

model = Path("models/navigation/Navigation.rct")
files = generate_python(model)
write_files(Path("generated/python"), files)
```

The generated directory must be on `PYTHONPATH` when importing the generated
modules from another application.

To generate editable regions for operation implementations, pass code-generation
options:

```python
from robotransform import PythonCodegenOptions, generate_python

files = generate_python(
    model,
    options=PythonCodegenOptions(operation_placeholders=True),
)
```

Each generated operation then contains a named
`<robotransform:operation ...>` region with a `NotImplementedError`. Replace the
statement inside that region with the function body. The generated file remains
valid Python before the placeholder is filled. The CLI equivalent is
`rt model.rct --python --operation-placeholders`.

### Generating DOT diagrams

`generate_dot` produces one Graphviz DOT state-machine diagram for every
generated AADL implementation containing a Behavior Annex. Nodes retain their
flattened AADL names. Initial states are green, final states use a red double
circle, and nested states are grouped in labelled clusters. State tooltips show
the original RoboChart path, nesting depth, and source location; transition
tooltips show depth changes and the hierarchy levels entered and exited.

```python
from pathlib import Path

from robotransform import generate_dot

model = Path("models/navigation/Navigation.rct")
files = generate_dot(model)
write_files(Path("generated/dot"), files)
```

The returned files are plain DOT text. With Graphviz installed, a diagram can
be rendered to SVG with:

```console
dot -Tsvg generated/dot/Adaptation_Analyse_Adaptation_Analyse_impl.dot \
    -o generated/dot/Adaptation_Analyse.svg
```

## RoboChart to AADL mapping

RoboTransform emits a layered AADL translation of RoboChart models. Packages
become AADL packages, modules become systems, controllers become processes,
state machines become threads with Behavior Annex state machines, and
events/connections become AADL ports/connections.

The target architecture is documented in [docs/mapping.rst](docs/mapping.rst).
It describes the intended layered mapping: architecture first, communication
second, and state-machine behaviour through the AADL Behavior Annex where the
semantics can be preserved.

Open topics:

- Richer AADL Behavior Annex rendering for complex actions and expressions.
- AADL Contract Annex support for generated assumptions and guarantees.
- Code generation from the resulting AADL model.
