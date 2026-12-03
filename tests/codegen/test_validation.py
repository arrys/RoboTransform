import json

import pytest

from robotransform.codegen.api import generate_python_from_aadl
from robotransform.pipeline import generate_python
from robotransform.robochart.convert import generate_aadl_model
from tests.paths import MODELS


CONTROLLER = MODELS / "artificial" / "05_controller_connections.rct"


@pytest.mark.parametrize(("damage", "diagnostic"), [
    ("syntax", "main.py:1: invalid syntax"),
    ("node", r"config.json node .* references missing MissingNode"),
    ("launcher", "main.py node imports disagree with config.json"),
    ("frame", r"config.json node .* references missing frame MissingFrame"),
])
def test_generation_api_rejects_invalid_bundle(monkeypatch, damage, diagnostic):
    from robotransform.codegen import api

    output = generate_python(CONTROLLER)
    if damage == "syntax":
        output["main.py"] = "def :\n"
    elif damage == "launcher":
        output["main.py"] = "pass\n"
    else:
        config = json.loads(output["config.json"])
        entry = next(iter(config.values()))
        if damage == "node":
            entry["class"] = "MissingNode"
        else:
            entry["config"]["eventIn"]["properties"][0]["property"]["class"] = "MissingFrame"
        output["config.json"] = json.dumps(config)

    monkeypatch.setattr(api, "generate", lambda *_, **_options: output)
    with pytest.raises(ValueError, match=diagnostic):
        generate_python_from_aadl(generate_aadl_model(CONTROLLER))


@pytest.mark.parametrize(("field", "value", "diagnostic"), [
    ("direction", "out", "incompatible port directions"),
    ("data_type", "Base_Types::Boolean", "incompatible port payloads"),
])
def test_generation_rejects_invalid_connected_ports(field, value, diagnostic):
    packages = generate_aadl_model(CONTROLLER)
    consumer = packages[0].public_types["Consumer"]
    setattr(consumer.features["ready"], field, value)
    with pytest.raises(ValueError, match=diagnostic + r".*Producer.ready -> .*Consumer.ready"):
        generate_python_from_aadl(packages)
