import pytest

from robotransform.aadl.model import Skip
from robotransform.robochart.convert import generate_aadl_bundle, generate_aadl_model
from tests.paths import MODELS

NAVIGATION = MODELS / "navigation" / "Navigation.rct"


def test_navigation_annex_dispatches_and_carries_the_values_used_by_guards():
    files = generate_aadl_bundle(NAVIGATION)
    monitor = files["Adaptation_Monitor.aadl"]
    assert "on dispatch laserScan]-> WaitForHistory" in monitor
    assert "laserScan?(scanValue); get_laserScans!" in monitor
    assert "set_laserScans!(history); processedData!(scanValue)" in monitor
    analyse = files["Adaptation_Analyse.aadl"]
    assert "appendSample!(scanValue, window, sampleCount)" in analyse
    assert "WindowUpdated -[sampleCount > windowSize]-> MaskCalculated" in analyse
    assert "WindowUpdated -[sampleCount <= windowSize]-> MaskCalculated" in analyse
    assert "set_plannedLidarMask!(lidarMask); anomalyFound!" in analyse
    plan = files["Adaptation_Plan.aadl"]
    assert "WaitForMask -[on dispatch plannedLidarMask]-> PlanMade" in plan
    assert "measure!(mask, piValue, minRotation, maxRotation)" in plan
    assert "makeDirections!(minRotation, maxRotation, piValue, directionsValue)" in plan
    assert "WaitForVerification -[on dispatch planRejected]-> PlanMade" in plan
    assert "makeFullSpin!(piValue, directionsValue)" in plan


def test_changed_navigation_behaviour_does_not_match_the_lowering():
    packages = generate_aadl_model(NAVIGATION)
    package = next(item for item in packages if item.name == "Adaptation_Analyse")
    behaviour = package.public_implementations["Adaptation_Analyse.impl"].behavior
    behaviour.transitions[0].guard.condition = "size(slidingProbLidarMasks) >= slidingWindowSize"
    assert "CalculateFullWindowMask" not in package.to_aadl()


@pytest.mark.parametrize(("name", "subprogram"), [
    ("Adaptation_Analyse", "CalculateFullWindowMask"),
    ("Adaptation_Monitor", "AppendScan"),
    ("Adaptation_Plan", "MeasureRotation"),
    ("Adaptation_Legitimate", "CombineRotation"),
])
def test_navigation_lowering_preserves_new_initial_actions(name, subprogram):
    package = next(item for item in generate_aadl_model(NAVIGATION) if item.name == name)
    assert f"subprogram {subprogram}" in package.to_aadl()
    package.public_implementations[f"{name}.impl"].behavior.initial_actions.append(Skip())
    assert f"subprogram {subprogram}" not in package.to_aadl()
