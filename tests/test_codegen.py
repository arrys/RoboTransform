from robotransform.aadl import (
    AADLPackage,
    BehaviorGuard,
    BehaviorAction,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    ComponentType,
    Connection,
    ConnectionEndpoint,
    DataField,
    Port,
    ProcessImplementation,
    Subcomponent,
    ThreadImplementation,
    TypeReference,
)
from robotransform.codegen import generate_python_from_aadl


def test_generate_python_from_aadl_thread_behavior():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="thread",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_implementations["Controller.impl"] = ThreadImplementation(
        name="Controller.impl",
        type_name="Controller",
        behavior=BehaviorSpecification(
            states=[BehaviorState("Idle", initial=True), BehaviorState("Moving")],
            transitions=[
                BehaviorTransition(
                    "Idle",
                    "Moving",
                    BehaviorGuard("on dispatch start"),
                    [BehaviorAction("speed := 10;", "assignment")],
                )
            ],
        ),
    )

    output = generate_python_from_aadl(package)

    assert "runtime.py" in output
    assert "example.py" in output
    assert "class Controller(ThreadStateMachine):" in output["example.py"]
    assert "self.start = EventPort('start')" in output["example.py"]
    assert "guard=GuardSpec(expression='on dispatch start', kind='expression', parts=[])" in output["example.py"]
    assert "ActionSpec(text='speed := 10;', kind='assignment', source=None)" in output["example.py"]


def test_generated_runtime_executes_simple_assignment_actions():
    package = AADLPackage(name="Example")
    output = generate_python_from_aadl(package)
    namespace = {}
    exec(output["runtime.py"], namespace)

    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            namespace["Transition"](
                source="Idle",
                destination="Moving",
                actions=[namespace["ActionSpec"](text="speed := 10;", kind="assignment")],
            )
        ],
    )

    transition = machine.enabled()[0]
    machine.step(transition)

    assert machine.state == "Moving"
    assert machine.speed == 10


def test_generate_python_from_aadl_data_fields():
    package = AADLPackage(name="Example")
    package.public_types["Direction"] = ComponentType(
        name="Direction",
        category="data",
        data_fields=[
            DataField("omega", "Base_Types::Float"),
            DataField("duration", "Base_Types::Float"),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "class Direction:" in output["example.py"]
    assert "omega: float" in output["example.py"]
    assert "duration: float" in output["example.py"]


def test_generate_python_from_aadl_sequence_data_field():
    package = AADLPackage(name="Example")
    package.public_types["SpinConfig"] = ComponentType(
        name="SpinConfig",
        category="data",
        data_fields=[
            DataField(
                "commands",
                TypeReference(
                    name="Direction",
                    collection_kind="sequence",
                    element_type="Direction",
                    source="[Direction]",
                ),
            ),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "commands: list[Direction]" in output["example.py"]


def test_generate_python_from_aadl_product_vector_and_matrix_data_fields():
    package = AADLPackage(name="Example")
    package.public_types["Samples"] = ComponentType(
        name="Samples",
        category="data",
        data_fields=[
            DataField(
                "coordinates",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="product",
                    element_types=["Base_Types::Float", "Base_Types::Float"],
                    source="real*real",
                ),
            ),
            DataField(
                "direction",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="vector",
                    element_type="Base_Types::Float",
                    dimensions=[3],
                    source="vector(real, 3)",
                ),
            ),
            DataField(
                "transform",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="matrix",
                    element_type="Base_Types::Float",
                    dimensions=[3, 3],
                    source="matrix(real, 3, 3)",
                ),
            ),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "coordinates: tuple[float, float]" in output["example.py"]
    assert "direction: list[float]" in output["example.py"]
    assert "transform: list[list[float]]" in output["example.py"]


def test_generate_python_from_aadl_instantiates_known_subcomponents():
    package = AADLPackage(name="Example")
    package.public_types["Worker"] = ComponentType(name="Worker", category="thread")
    package.public_types["Controller"] = ComponentType(name="Controller", category="process")
    package.public_implementations["Controller.impl"] = ProcessImplementation(
        name="Controller.impl",
        type_name="Controller",
        subcomponents={
            "worker": Subcomponent(
                name="worker",
                category="thread",
                component_type="Worker",
                component_implementation="impl",
            )
        },
    )

    output = generate_python_from_aadl(package)

    assert "self.worker = Worker()" in output["example.py"]


def test_generate_python_from_aadl_wires_connection_endpoints():
    package = AADLPackage(name="Example")
    package.public_types["Worker"] = ComponentType(
        name="Worker",
        category="thread",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="process",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_implementations["Controller.impl"] = ProcessImplementation(
        name="Controller.impl",
        type_name="Controller",
        subcomponents={
            "worker": Subcomponent(
                name="worker",
                category="thread",
                component_type="Worker",
                component_implementation="impl",
            )
        },
        connections=[
            Connection(
                name="start_to_worker",
                source=ConnectionEndpoint(feature="start"),
                destination=ConnectionEndpoint(component="worker", feature="start"),
            )
        ],
    )

    output = generate_python_from_aadl(package)

    assert "self.worker = Worker()" in output["example.py"]
    assert "self.worker.start = self.start" in output["example.py"]
