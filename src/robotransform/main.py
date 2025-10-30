# https://git.rys.one/phd/robosapiens/rsio/-/blob/main/src/rsio/
# https://github.com/textX/textX
from dataclasses import dataclass
from pathlib import Path

import arklog
from textx import metamodel_from_str
from jinja2 import Environment, FileSystemLoader, Template
import io
from typing import Union, Optional


# class RCPackage:
#     def __init__(self, name):
#         self.name = name


@dataclass
class MapleKStore:
    monitor: Path
    analysis: Path
    plan: Path
    legitimate: Path
    execute: Path
    knowledge: Path

    def verify(self):
        pass

    def load(self):
        m = parse_robochart(self.monitor)
        a = parse_robochart(self.analysis)
        p = parse_robochart(self.plan)
        l = parse_robochart(self.legitimate)
        e = parse_robochart(self.execute)
        k = parse_robochart(self.knowledge)
        return m, a, p, l, e, k


def parse_robochart(source: Path) -> RCPackage:
    arklog.debug(f"Parsing ({source}).")
    metamodel_path = Path(__file__).resolve().parent / "robochart.tx"
    # metamodel = metamodel_from_str(metamodel_path.read_text(), classes=[RCPackage])
    metamodel = metamodel_from_str(metamodel_path.read_text())
    return metamodel.model_from_str(source.read_text())


def get_template(name: str) -> Template:
    environment = Environment(loader=FileSystemLoader(Path(__file__).resolve().parent / "templates"))
    templates = {
        "messages": "messages.aadl",
        "logical": "logical.aadl",
    }
    if found := templates.get(name):
        return environment.get_template(found)
    else:
        raise ValueError(f"No template found for name '{name}'")


def write_output(data: str, output: Optional[Union[io.TextIOBase, Path, str]] = None) -> str:
    if output is None:
        return data
    if isinstance(output, (str, Path)):
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(data)
    elif isinstance(output, io.TextIOBase):
        output.write(data)
        output.flush()
    else:
        raise TypeError(f"Unsupported output type: {type(output)}.")
    return data


def dump_messages(robo_chart_package: RCPackage, output: Optional[Union[io.TextIOBase, Path, str]] = None) -> None:
    template = get_template("messages")
    output = output if output else Path("output/generated/messages/messages.aadl")
    write_output(template.render(types=robo_chart_package.types), output)


def dump_logical(store: MapleKStore, output: Optional[Union[io.TextIOBase, Path, str]] = None) -> None:
    template = get_template("logical")
    output = output if output else Path("output/generated/LogicalArchitecture.aadl")
    elements = store.load()
    write_output(template.render(elements=elements), output)


def main():
    pass


if __name__ == "__main__":
    main()
