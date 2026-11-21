"""Reviewable expression catalogue; expected Python is handwritten, never regenerated."""

from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Case:
    id: str
    robochart: str
    python: str
    inputs: tuple[dict, ...] = ({},)
    note: str = ""


NUMBERS = tuple({"a": a, "b": b} for a, b in product((-3, 0, 2, 7), repeat=2))
BOOLS = tuple({"a": a, "b": b} for a, b in product((False, True), repeat=2))
DOMAINS = tuple({"domains": {"int": values}} for values in ([], [-2, -1], [0], [1], [-1, 0, 1, 2]))


def catalogue():
    cases = []

    def add(name, source, python, inputs=({},), note=""):
        cases.append(Case(name, source, python, inputs, note))

    for name, source, python in (
        ("integer", "42", "42"), ("decimal", "2.5", "2.5"),
        ("string", r'"hello\nworld"', r"'hello\nworld'"),
        ("true", "true", "True"), ("false", "false", "False"),
        ("boolean_case", "TRUE", "True"), ("whitespace", "  1 \n + 2 ", "1 + 2"),
        ("empty_sequence", "<>", "[]"), ("spaced_empty_sequence", "< >", "[]"),
        ("sequence", "<1, 2, 3>", "[1, 2, 3]"),
        ("tuple_empty", "(| |)", "()"), ("tuple_single", "(| 1 |)", "(1,)"),
        ("tuple", "(| 1, true |)", "(1, True)"),
        ("set_empty", "{}", "{*()}"), ("set_duplicates", "{1, 2, 1}", "{1, 2, 1}"),
        ("vector", "[|1, 2|]", "[1, 2]"),
        ("matrix", "[|1, 2; 3, 4|]", "[[1, 2], [3, 4]]"),
        ("precedence", "1 + 2 * 3", "1 + 2 * 3"),
        ("parentheses", "(1 + 2) * 3", "(1 + 2) * 3"),
        ("associativity", "8 - 3 - 1", "8 - 3 - 1"),
        ("double_negative", "--2", "--2"),
        ("qualified", "pkg::value", "pkg__value"),
        ("record_empty", "R(| |)", "R()"),
        ("record", "R(| x = 1, y = 2 |)", "R(x=1, y=2)"),
        ("attribute", "obj.value", "obj.value"),
        ("qualified_attribute", "obj.child::value", "obj.child.value"),
        ("index", "items[0]", "items[0]"),
        ("multi_index", "grid[0, 1]", "grid[0, 1]"),
        ("call_empty", "answer()", "answer()"),
        ("call_args", "add(1, 2)", "add(1, 2)"),
        ("postfix_chain", "R(| x = <1, 2> |).x[1]", "R(x=[1, 2]).x[1]"),
        ("since", "since(timer)", "robo_since('timer')"),
        ("since_entry", "sinceEntry(pkg::state)", "robo_since_entry('pkg::state')"),
        ("transpose", "transpose(matrix)", "robo_transpose(matrix)"),
        ("inverse", "inverse(matrix)", "robo_inverse(matrix)"),
    ):
        add(name, source, python)
    for name in ("result", "to", "from", "real"):
        add("special_" + name, name, name,
            note="The source API emits 'from', a Python keyword; source compilation fails although its AST evaluates.")
    for op, name in (("+", "add"), ("-", "subtract"), ("*", "multiply"), ("/", "divide"), ("%", "modulo"),
                     ("==", "equal"), ("!=", "unequal"), (">", "greater"), (">=", "greater_equal"),
                     ("<", "less"), ("<=", "less_equal")):
        add(name, f"a {op} b", f"a {op} b", NUMBERS)
    for name, op, python in (("and", "/\\", "a and b"), ("or", "\\/", "a or b"),
                             ("implies", "=>", "not a or b"), ("iff", "iff", "a == b")):
        add(name, f"a {op} b", python, BOOLS)
    add("not", "not a", "not a", BOOLS)
    add("negate", "-a", "-a", NUMBERS)
    for op, name in (("cat", "concat"), ("^", "caret_concat")):
        add(name, f"a {op} b", "a + b", tuple({"a": a, "b": b} for a, b in product(([], [1], [2, 3]), repeat=2)))
    add("membership", "a in items", "a in items", tuple({"a": a} for a in (-1, 0, 1, 2)))
    add("conditional", "if a then 1 else 2 end", "1 if a else 2", BOOLS)
    add("short_circuit_and", r"false /\ (1 / 0 > 0)", "False and 1 / 0 > 0")
    add("short_circuit_or", r"true \/ (1 / 0 > 0)", "True or 1 / 0 > 0")
    add("conditional_lazy", "if true then 1 else 1 / 0 end", "1 if True else 1 / 0")
    add("let", "let x == 1, y == 2 @ x + y", "robo_let({'x': 1, 'y': 2}, lambda x, y: x + y)")
    add("cast", "a as int", "robo_as(a, int)", ({"a": 2.5}, {"a": "3"}, {"a": "bad"}))
    add("type_check", "a is int", "isinstance(a, int)", ({"a": 1}, {"a": 1.5}, {"a": "a"}))
    add("qualified_type", "a is pkg::Type", "isinstance(a, pkg__Type)", ({"a": 1},))
    add("parenthesized_type", "(a is int)", "isinstance(a, int)", ({"a": 1},))
    add("enum_literal_resolution", "Color::red", "Color__red", note="Parsed as a flattened name, not TypeLiteral; reviewer must confirm model name resolution.")
    for kind in ("forall", "exists", "exists1"):
        for filtered in (False, True):
            predicate = "lambda x: x > 0" if filtered else "None"
            add(f"{kind}_{filtered}", f"{kind} x: int {'| x > 0 ' if filtered else ''}@ x == 1",
                f"robo_{kind}([('x', 'int')], {predicate}, lambda x: x == 1)", DOMAINS)
    add("multiple_variables", "forall x: int, y: int @ x == y",
        "robo_forall([('x', 'int'), ('y', 'int')], None, lambda x, y: x == y)", DOMAINS)
    for filtered in (False, True):
        add(f"lambda_{filtered}", f"lambda x: int {'| x > 0 ' if filtered else ''}@ x + 1",
            "robo_lambda([('x', 'int')], lambda x: x > 0, lambda x: x + 1)" if filtered else "robo_lambda([('x', 'int')], None, lambda x: x + 1)",
            tuple({"apply": [x]} for x in (-1, 0, 1, 2)))
        add(f"the_{filtered}", f"the x: int {'| x > 0 ' if filtered else ''}@ x",
            f"robo_the([('x', 'int')], {'lambda x: x > 0' if filtered else 'None'}, lambda x: x)", DOMAINS)
    for predicate, expression in product((False, True), repeat=2):
        add(f"comprehension_{predicate}_{expression}",
            "{x: int" + (" | x > 0" if predicate else "") + (" @ x + 1" if expression else "") + "}",
            f"robo_set_comprehension([('x', 'int')], {'lambda x: x > 0' if predicate else 'None'}, {'lambda x: x + 1' if expression else 'None'})", DOMAINS)
    add("set_range", "{a to b}", "robo_set_range(a, b)", NUMBERS)
    for left, right, unbounded in product(("[", "("), ("]", ")"), (False, True)):
        add(f"range_{left == '['}_{right == ']'}_{unbounded}", f"{left}a, {'' if unbounded else 'b'}{right}",
            f"robo_range(a, {'None' if unbounded else 'b'}, {left == '['}, {right == ']'})", NUMBERS,
            "Interval descriptor; unbounded syntax is a translator extension, absent from robochart.tx." if unbounded else "Interval descriptor, not an enumerated set.")
    return tuple(cases)


CASES = catalogue()


def production_cases():
    """Original syntax cases plus executable versions with explicit finite domains."""
    from robotransform.expressions.syntax import DefiniteDescription, Quantifier, SetComprehension, parse_expression
    for case in CASES:
        yield case
        parsed = parse_expression(case.robochart)
        if not isinstance(parsed, (Quantifier, DefiniteDescription, SetComprehension)):
            continue
        is_set = isinstance(parsed, SetComprehension)
        core = case.robochart[1:-1] if is_set else case.robochart
        declaration = core.split('|', 1)[0].split('@', 1)[0].strip()
        predicate = core.split('|', 1)[1].split('@', 1)[0].strip() if '|' in core else ''
        body = core.split('@', 1)[1].strip() if '@' in core else ''
        bounds = ' /\\ '.join(f'{v.name} in domain' for v in parsed.variables)
        source = declaration + ' | ' + bounds + (f' /\\ ({predicate})' if predicate else '')
        if body:
            source += ' @ ' + body
        if is_set:
            source = '{' + source + '}'
        inputs = tuple({'domain': values['domains']['int']} for values in case.inputs)
        yield Case(case.id + '_bounded', source, '', inputs)

    yield Case('index_first', 'items[1]', '')
    yield Case('index_last', 'items[size(items)]', '')
    yield Case('matrix_index', 'matrix[2, 1]', '')
    yield Case('index_out_of_range', 'items[4]', '')


PRODUCTION_CASES = tuple(production_cases())
