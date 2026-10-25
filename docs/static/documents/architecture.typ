// High-level overview of the RoboSapiens model-to-code toolchain.
//
// Render next to this source (the PDF is gitignored):
//   typst compile docs/static/documents/architecture.typ \
//                docs/static/documents/architecture.pdf
//
// Style notes: keep one idea per slide; the diagrams are schematic on purpose.

#import "@preview/touying:0.8.0": *
#import themes.simple: *
#import "@preview/codly:1.3.0": *
#import "@preview/codly-languages:0.1.1": *
#show: codly-init.with()

#let rct = [*.rct*]
#let aadl = [AADL]
#let rt = [robotransform]
#let showRawIt(it) = raw(block: false, lang: none, it)

#show: simple-theme.with(
  aspect-ratio: "16-9",
  config-page(
    // An explicit 16:9 canvas, so the type sizes below are readable.
    width: 1280pt,
    height: 720pt,
    margin: (top: 46pt, bottom: 46pt, x: 60pt),
    fill: white,
  ),
  config-colors(
    primary: rgb("#14507d"),
    neutral-lightest: white,
  ),
  title: [RoboSapiens Model-to-Code Toolchain],
  subtitle: [From RoboChart models to runnable, self-adaptive Python],
  author: [Arkadiusz Michał Ryś],
  date: datetime.today(),
  footer: [#rt — the transformation engine · robosapiensIO — the distributed runtime],
)

// Set after the theme, which otherwise overrides these.
#set text(size: 21pt)
#set heading(numbering: none)

#let note(body) = box(
  fill: rgb("#e8f1f8"),
  stroke: rgb("#14507d"),
  inset: 12pt,
  radius: 4pt,
  width: 100%,
  text(size: 20pt, fill: rgb("#0f2a43"))[#body],
)

#let codebox(body) = box(
  fill: rgb("#f4f6f8"),
  stroke: rgb("#9fb3c8"),
  inset: 12pt,
  radius: 4pt,
  width: 100%,
  text(size: 16pt)[#body],
)

#let card(fill, body) = box(
  fill: rgb(fill),
  inset: 10pt,
  radius: 4pt,
  text(fill: white, size: 19pt)[#body],
)

= Why this exists

RoboChart models describe *adaptive* systems: behaviour is not fixed, it reacts
to events at run time.

- An engineer writes a chart: states, transitions, guards, actions.
- Someone else must turn that into *deployed software*.
- ...but the same model has to remain editable, reviewable and regenerable.

#note[
  The transformation is a *product*, not a one-off export.
]

#v(1fr)
*The contract we optimise for:* regenerate freely without destroying hand-written code.

= The pipeline at a glance

#align(center)[
  #card("#123a5c", [#rct source])
  #h(6pt) $arrow.r$ #h(6pt)
  #card("#14507d", [Stage 1 · #rt])
  #h(6pt) $arrow.r$ #h(6pt)
  #card("#1a6ea8", [#aadl model])
  #h(6pt) $arrow.r$ #h(6pt)
  #card("#2288c8", [Stage 2 · #rt])
  #h(6pt) $arrow.r$ #h(6pt)
  #card("#3aa5de", [Python packages])
]

#v(0.6cm)
- Stage 1 is *model-to-model*: #rct → #aadl. No Python decisions yet.
- Stage 2 is *model-to-code*: #aadl → Python.

#note[
  The split at #aadl is the central design choice. #aadl is an industry
  standard, so the model stays useful to other tools — and stage 2 can run
  *without* the original RoboChart source.
]

= Stage 1 — RoboChart to AADL

*Input:* one or more #rct files. *Output:* one #aadl unit per package.

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  [*Parsing*],
  [*Model construction*],
  [
    - Grammar `robochart.tx`, executed by *textX*.
    - Python classes in `concepts.py` (72 of them) receive parsed nodes.
    - `Store` resolves `import` statements, collecting the whole model.
  ],
  [
    - Each `stm` becomes a thread implementation.
    - Events and ports become #aadl features.
    - The `messages` package is derived from the data types.
    - A trace sidecar (`*.trace.json`) records structural provenance.
  ],
)

#note[
  Import resolution asks the *filesystem* what a file is, so `A.rct` and
  `a.rct` are correctly the same file on Windows *and* on Linux.
]

= Stage 2 — AADL to Python

*Input:* an #aadl model. *Output:* importable Python modules.

- Components become classes: processes, threads, systems, data types.
- Every thread becomes a `ThreadStateMachine` holding explicit
  `StateSpec` / `Transition` / `GuardSpec` / `ActionSpec` tables.
- The result is *plain data plus behaviour* — readable and debuggable.

#v(0.4cm)
Two details matter more than the rest:

#grid(
  columns: (1fr, 1fr),
  gutter: 10pt,
  [*Editable operation regions*],
  [*Regeneration is non-destructive*],
  [
    Operations render as marked stubs such as
    #box[ #showRawIt("<robotransform:operation name='...'>") ].
    Users fill the bodies in by hand.
  ],
  [
    On regeneration the previous bodies are re-inserted.
    Generation is *refused* if it would delete an operation.
  ],
)

= Expressions are compiled, not interpreted

RoboChart expressions arrive as text (`not awaitingAdaptation`). Parsing them at
run time on every guard evaluation would be slow and fragile. Instead they are
compiled *once*, at generation time, into Python:

#align(center)[
  #card("#123a5c", [guard text])
  #h(5pt) $arrow.r$ #h(5pt)
  #card("#14507d", [AST])
  #h(5pt) $arrow.r$ #h(5pt)
  #card("#1a6ea8", [Python lambda])
]

#v(0.5cm)
- Free identifiers resolve against a per-machine environment: variables, ports,
  operations, clocks and states.
- Guards compile to `predicate(self) -> bool`; actions to `effect(self)`.
- A short-circuit lambda runs on non-Python targets too, so semantics survive
  when codegen cannot emit Python.

#note[
  A negated guard becomes a compiled `not _env['flag']` — and both complementary
  guards stay distinct, so neither branch becomes unreachable.
]

= The runtime is copied, not depended on

Generated projects must run *anywhere*, so #rt ships no runtime dependency.
The runtime is copied *byte-identical* into your project — a test asserts it —
and it is dependency-free.

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  [*Ports*],
  [*Clocks*],
  [*The machine*],
  [
    `EventPort`, `EventDataPort`.
    Queue-based dispatch with explicit `send` / `receive`.
  ],
  [
    `VirtualClock` for tests, `MonotonicClock` for production.
    Deterministic by default.
  ],
  [
    `ThreadStateMachine.enabled()` returns the transitions possible *now*;
    `step(transition)` commits one.
  ],
)

#note[
  Stepping is explicit: the host decides when time passes and what happens next.
]

= Interchange: the boundary is a file

Because stage 2 consumes only #aadl, the boundary is a single JSON file.

#codebox([
  ```bash
  rt to-aadl   Concept/MAPLE-K.rct    --output build/
  rt to-python build/model.aadl.json  --output nodes/
  ```
])

#v(0.4cm)
- The source #rct can be deleted between the two commands — proven by a test.
- The backend imports *no* parser library, so it cannot accidentally depend on
  the frontend. Also proven by a test.

#note[
  Regenerating from a model rather than from source keeps reviews small and
  tooling stable.
]

= How correctness is established

Behaviour is specified by large conformance corpora checked into the repository,
not by hand-written expectations.

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  [576 *expression* cases],
  [21 *action* cases],
  [5 *real* models],
  [parsed, compiled, replayed and compared],
  [assignment, wait, send/receive, branches, deadlines],
  [navigation, turtlebot, screw — parsed, generated, imported, *executed*],
)

#v(0.5cm)
#note[
  The corpora are exported to standalone files and replayed in a clean
  interpreter, so behaviour is judged on its own — not on the generator's
  internal state.
]

#v(0.3cm)
Every fix in this toolchain came from a gap in this harness: the dropped `not`,
a duplicated package, a dangling runtime import.

= robosapiensIO consumes the engine

#rt is a library; *robosapiensIO* (rpio) is the deployment story on top of it.
rpio deliberately does *not* generate Python itself. It feeds the #aadl back
through its own parser and intermediate language, so every node uses the same
templates, runtime and preservation rules as every other rpio workflow.

#codebox([
  ```bash
  Concept/*.rct  ──#rt stage 1──▶  AADL
                 ──#rt stage 2──▶  semantic Python
                                    │
                       rpio AADL_parser ──▶ intermediate language
                                    │
                        swc2code_py ──▶ node code + model package
  ```
])

= Anatomy of a generated node

For each #aadl process, rpio emits a self-contained, runnable directory:

#codebox([
  ```bash
  Adaptation/
    Adaptation.py     # the rpio Node: ports, callbacks, operations
    model/            # #rt-generated semantics
      adaptation.py   adaptation_execute.py   robo_types.py
      runtime/        messages.py   __init__.py
    messages.py       # MQTT / Redis message bindings
    config.yaml       # broker and topic configuration
    Dockerfile        requirements.txt
  ```
])

#note[
  `Adaptation.py` is regenerated, but its custom-code regions survive. `model/`
  holds the state machines the node drives. Model semantics and ROS/MQTT wiring
  therefore stay in separate, individually testable files.
]

= End-to-end in one picture

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  [*1 · Model*],
  [*2 · Generate*],
  [*3 · Run*],
  [
    Author charts under `Concept/`.
    #box[ #showRawIt("rt to-aadl") ] then emits one #aadl unit per package, plus traces.
  ],
  [
    #box[ #showRawIt("rt to-python") ] emits modules and a copied runtime;
    rpio wraps them into deployable nodes.
  ],
  [
    The node starts and state machines step on incoming events.
    Guards are evaluated as compiled predicates.
  ],
)

#v(0.6cm)
#align(center)[
  #box(fill: rgb("#2288c8"), inset: 10pt, radius: 4pt, width: 100%)[
    #text(fill: white, size: 17pt)[One model. One transformation. Many deployments.]
  ]
]

= Three lessons worth keeping

#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  [*Test at the boundary*],
  [*Resolve identity correctly*],
  [*Compile, don't interpret*],
  [
    The two stages, the interchange file and the replayable corpora are all
    testable *without* the generator's internals.
  ],
  [
    Case-insensitive filesystems are the norm on developer machines and rare
    in CI. Deduplicate on file identity, never on spelling.
  ],
  [
    Compiling guard and action text once, at generation time, keeps the hot
    path fast and the semantics explicit.
  ],
)

#v(0.7cm)
#align(center)[
  #text(size: 16pt, fill: rgb("#9fc5e8"))[RoboChart → AADL → Python → self-adaptive nodes]
]