from robotransform.robochart.convert import generate_aadl_bundle, generate_aadl_model
from tests.paths import MODELS

NAVIGATION = MODELS / "navigation" / "Navigation.rct"


def test_navigation_legitimate_has_executable_annex_transitions():
    files = generate_aadl_bundle(NAVIGATION)
    annex = files["Adaptation_Legitimate.aadl"]
    assert "Dispatch_Protocol => Aperiodic;" in annex
    assert "WaitForSignal, WaitForMasks, WaitForDirections: complete state;" in annex
    assert "VerificationDone: final state;" not in annex
    assert "WaitForSignal -[on dispatch verifyPlan]-> WaitForMasks" in annex
    assert "get_lidarMasks!" in annex
    assert "WaitForMasks -[on dispatch lidarMasks]-> WaitForDirections" in annex
    assert "lidarMasks?(lidarMasksValue); get_directions!" in annex
    assert "directions?(directionsValue); verificationCompleted := false; i := 1;" in annex
    assert "prepare!(lidarMasksValue, directionsValue, combinedMask, rotationCount)" in annex
    assert "combine!(directionsValue, i, combinedMask); i := i + 1" in annex
    assert "evaluate!(combinedMask, planLegitimated); verificationCompleted := true" in annex
    assert "planAccepted!" in annex and "planRejected!" in annex
    assert "-- RoboChart action:" not in annex
    assert "in out event data port messages::BoolLidarMaskHistory;" in annex
    assert "data BoolLidarMaskHistory" in files["messages.aadl"]
    assert "lidarMasks_Legitimate: in out event data port messages::BoolLidarMaskHistory;" in files["Adaptation_Knowledge.aadl"]


def test_navigation_lowering_does_not_substitute_a_changed_guard():
    packages = generate_aadl_model(NAVIGATION)
    package = next(item for item in packages if item.name == "Adaptation_Legitimate")
    implementation = package.public_implementations["Adaptation_Legitimate.impl"]
    implementation.behavior.transitions[0].guard.condition = "i < size(directions_var.commands)"
    generated = package.to_aadl()
    assert "PrepareVerification" not in generated
    assert "i < size(directions_var.commands)" in generated
