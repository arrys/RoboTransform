from pathlib import Path
from unittest.mock import patch

from robotransform.extraction import extract_robochart
from robotransform.utils import parse_robochart


def test_extracts_functions_contracts_python_and_source_locations():
    fixture = Path(__file__).parent / "data" / "artificial" / "03_interfaces_functions.rct"

    extraction = extract_robochart(fixture)
    function = next(item for item in extraction.functions if item.name == "clamp")

    assert function.parameters == ("value", "lower", "upper")
    assert function.return_type == "real"
    assert function.source.startswith("function clamp")
    assert function.location.path == fixture.resolve()
    assert (function.location.line, function.location.column) == (18, 1)
    assert [condition.source for condition in function.preconditions] == ["lower <= upper"]
    assert [condition.python_source for condition in function.postconditions] == [
        "result >= lower",
        "result <= upper",
    ]
    assert function.preconditions[0] in extraction.expressions
    compile(function.python_source, "clamp.py", "exec")
    assert "def clamp(value, lower, upper):" in function.python_source
    assert "assert lower <= upper, 'lower <= upper'" in function.python_source


def test_extracts_all_expression_roots_in_source_order_with_owners():
    source = """package Example
function positive(value : int) : boolean {
  precondition value > 0
  postcondition result == true
}
stm Machine {
  var count : int = 1 + 2
  state Ready {}
}
"""
    model = parse_robochart(source)

    extraction = extract_robochart(model)

    assert [item.source for item in extraction.expressions] == ["value > 0", "result == true", "1 + 2"]
    assert [item.python_source for item in extraction.expressions] == ["value > 0", "result == True", "1 + 2"]
    assert extraction.expressions[0].owner == ("Example", "positive")
    assert extraction.expressions[2].owner == ("Example", "Machine", "count")
    for expression in extraction.expressions:
        assert source[expression.location.start:expression.location.end] == expression.source


def test_keeps_untranslatable_expression_with_error_instead_of_dropping_it():
    source = """package Example
function typed(value : int) : boolean {
  postcondition value as int == result
}
"""

    with patch("robotransform.extraction.expression_to_python_source", side_effect=ValueError("unsupported")):
        extraction = extract_robochart(source)

    assert len(extraction.expressions) == 1
    expression = extraction.expressions[0]
    assert expression.source == "value as int == result"
    assert expression.python_source is None
    assert expression.translation_error == "unsupported"


def test_extracts_expression_from_nested_state_entry_action():
    fixture = Path(__file__).parent / "data" / "navigation" / "Adaptation_Analyse.rct"

    extraction = extract_robochart(fixture)
    expression = next(item for item in extraction.expressions if "laserScanToMask" in item.source)

    assert expression.source == "slidingProbLidarMasks ^ < laserScanToMask(data) >"
    assert expression.python_source == "slidingProbLidarMasks + [laserScanToMask(data)]"
    assert expression.context == (
        "entry slidingProbLidarMasks = slidingProbLidarMasks ^ < laserScanToMask(data) >"
    )
    assert expression.owner == ("Adaptation_Analyse", "Adaptation_Analyse", "AnalyseAnomaly", "AddToSlidingWindow")
    source = fixture.read_text()
    assert source[expression.location.start:expression.location.end] == expression.source


def test_extracts_every_expression_from_multiline_entry_block():
    fixture = Path(__file__).parent / "data" / "navigation" / "Adaptation_Analyse.rct"

    extraction = extract_robochart(fixture)
    block = [
        item
        for item in extraction.expressions
        if item.context and item.context.startswith("entry\n") and "check for values" in item.context
    ]

    assert [item.source for item in block] == [
        "mapMask(lambda x : real @ x > occlusionThreshold, probLidarMask)",
        "foldSeq(orBoolLidarMasks, maskRotations(round(occlusionSensitivity/lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(orBoolLidarMasks, maskRotations(round(-occlusionSensitivity/lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(andBoolLidarMasks, maskRotations(round(occlusionSensitivity/lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(andBoolLidarMasks, maskRotations(round(-occlusionSensitivity/lidarMask.baseAngle), lidarMask), lidarMask)",
        "orBoolLidarMasks(lidarMask, behindRobotMask)",
        "bconcat(lidarMasks_var,<lidarMask>)",
    ]
    assert [item.python_source for item in block] == [
        "mapMask(robo_lambda([('x', 'real')], None, lambda x: x > occlusionThreshold), probLidarMask)",
        "foldSeq(orBoolLidarMasks, maskRotations(round(occlusionSensitivity / lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(orBoolLidarMasks, maskRotations(round(-occlusionSensitivity / lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(andBoolLidarMasks, maskRotations(round(occlusionSensitivity / lidarMask.baseAngle), lidarMask), lidarMask)",
        "foldSeq(andBoolLidarMasks, maskRotations(round(-occlusionSensitivity / lidarMask.baseAngle), lidarMask), lidarMask)",
        "orBoolLidarMasks(lidarMask, behindRobotMask)",
        "bconcat(lidarMasks_var, [lidarMask])",
    ]
    assert all(item.context == block[0].context for item in block)


def test_extracts_and_translates_navigation_function_library():
    fixture = Path(__file__).parent / "data" / "navigation" / "mask_functions.rct"

    extraction = extract_robochart(fixture)

    assert [function.name for function in extraction.functions] == [
        "laserScanToMask",
        "combineProbLidarMasks",
        "addProbLidarMasks",
        "subProbLidarMasks",
        "combineBoolLidarMasks",
        "orBoolLidarMasks",
        "andBoolLidarMasks",
        "maskRotations",
        "mapMask",
        "divProbLidarMask",
        "maskDist",
    ]
    assert all(len(function.postconditions) == 1 for function in extraction.functions)
    assert all(function.postconditions[0].translation_error is None for function in extraction.functions)
    assert all("return " in function.python_source for function in extraction.functions)
    for function in extraction.functions:
        assert function.location.path == fixture.resolve()
        compile(function.python_source, f"{function.name}.py", "exec")

    laser_scan = extraction.functions[0]
    assert "return ProbLidarMask(values=" in laser_scan.python_source
    assert "lambda range: 1 if range < 0 and range > 12 else 0" in laser_scan.python_source
    assert extraction.functions[5].python_source.endswith(
        "return combineBoolLidarMasks(robo_lambda([('a', 'boolean'), ('b', 'boolean')], None, lambda a, b: a or b), mask1, mask2)"
    )
    assert extraction.functions[-1].python_source.endswith(
        "return foldSeq(robo_lambda([('x', 'real'), ('y', 'real')], None, lambda x, y: x + y), "
        "mapSeq(robo_lambda([('a', 'boolean'), ('b', 'boolean')], None, lambda a, b: 1 if a != b else 0), "
        "zipSeqs(mask1.values, mask2.values)), 0)"
    )
