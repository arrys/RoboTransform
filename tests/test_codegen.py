from robotransform.aadl import (
    AADLPackage,
    BehaviorGuard,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    ComponentType,
    Port,
    ThreadImplementation,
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
            transitions=[BehaviorTransition("Idle", "Moving", BehaviorGuard("on dispatch start"), ["speed := 10;"])],
        ),
    )

    output = generate_python_from_aadl(package)

    assert "runtime.py" in output
    assert "example.py" in output
    assert "class Controller(ThreadStateMachine):" in output["example.py"]
    assert "self.start = EventPort('start')" in output["example.py"]
    assert "Transition(source='Idle', destination='Moving', guard='on dispatch start', actions=['speed := 10;'])" in output["example.py"]
