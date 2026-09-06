"""Compile RoboChart/BA expressions into Python callables before deployment."""
from __future__ import annotations

import ast

from .syntax import expression_to_python_ast, tokenize_expression


class _RuntimeIndexing(ast.NodeTransformer):
    def visit_Subscript(self, node):
        self.generic_visit(node)
        return ast.Call(func=ast.Name(id='robo_get_item', ctx=ast.Load()),
                        args=[node.value, node.slice], keywords=[])


class _Bindings(ast.NodeTransformer):
    def __init__(self, environment):
        self.environment = environment
        self.bound = set()

    def visit_Name(self, node):
        if node.id in self.bound:
            return node
        return ast.Subscript(value=ast.Name(id=self.environment, ctx=ast.Load()),
                             slice=ast.Constant(node.id), ctx=ast.Load())

    def visit_Lambda(self, node):
        previous = self.bound
        self.bound = previous | {arg.arg for arg in node.args.args}
        node.body = self.visit(node.body)
        self.bound = previous
        return node


def _lambda(arguments, body):
    return ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=n) for n in arguments],
                                        kwonlyargs=[], kw_defaults=[], defaults=[]), body=body)


def _fresh_name(tree, prefix):
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used.update(n.arg for n in ast.walk(tree) if isinstance(n, ast.arg))
    while prefix in used:
        prefix += '_'
    return prefix


def compile_expression(source: str) -> str:
    """Return a Python lambda accepting an explicit environment dictionary.

    Bindings are lexical, including nested lambdas and let expressions. Indexing
    is lowered to runtime helpers, so native Python and standalone evaluation
    have identical semantics.
    """
    tree = _FiniteDomains().visit(expression_to_python_ast(source))
    tree = _RuntimeIndexing().visit(tree)
    environment = _fresh_name(tree, '_env')
    body = _Bindings(environment).visit(tree.body)
    return ast.unparse(ast.fix_missing_locations(_lambda([environment], body)))


def compile_target(source: str) -> str:
    """Return a setter lambda (machine, value) for a structural assignment target."""
    node = expression_to_python_ast(source).body
    def operand(value):
        lowered = _RuntimeIndexing().visit(_FiniteDomains().visit(value))
        environment = _fresh_name(lowered, '_env')
        body = _Bindings(environment).visit(lowered)
        return ast.unparse(ast.fix_missing_locations(_lambda([environment], body)))
    if isinstance(node, ast.Name):
        return f"lambda _ctx, _value: _ctx._set_variable({node.id!r}, _value)"
    if isinstance(node, ast.Attribute):
        receiver = operand(node.value)
        return f"lambda _ctx, _value: _ctx._set_attribute(({receiver})(_ctx._expression_names()), {node.attr!r}, _value)"
    if isinstance(node, ast.Subscript):
        # Work from the source AST directly; unparsed Python tuples are not
        # RoboChart intervals and must not be sent back through the parser.
        receiver, index = operand(node.value), operand(node.slice)
        return (f"lambda _ctx, _value: _ctx._set_item(({receiver})(_ctx._expression_names()), "
                f"({index})(_ctx._expression_names()), _value)")
    raise ValueError(f"Unsupported assignment target: {source!r}")

class _FiniteDomains(ast.NodeTransformer):
    """Lower finite quantification from the shared AST, never from regex text."""

    def visit_Call(self, node):
        # The sequence toolkit filters a sequence by membership in a set.
        # A predicate-only comprehension can be tested per sequence element.
        if (isinstance(node.func, ast.Name) and node.func.id == 'filter'
                and len(node.args) == 2 and isinstance(node.args[1], ast.Call)
                and isinstance(node.args[1].func, ast.Name)
                and node.args[1].func.id == 'robo_set_comprehension'):
            declarations, predicate, body = node.args[1].args
            if (len(declarations.elts) == 1 and isinstance(predicate, ast.Lambda)
                    and isinstance(body, ast.Constant) and body.value is None):
                node.args = [predicate, node.args[0]]
        self.generic_visit(node)
        if not isinstance(node.func, ast.Name):
            return node
        name = node.func.id
        if name not in {'robo_forall', 'robo_exists', 'robo_exists1', 'robo_the', 'robo_set_comprehension'}:
            return node
        declarations, predicate, body = node.args
        names = [item.elts[0].value for item in declarations.elts]
        conditions = []

        def conjuncts(value):
            if isinstance(value, ast.BoolOp) and isinstance(value.op, ast.And):
                for child in value.values:
                    conjuncts(child)
            else:
                conditions.append(value)

        if isinstance(predicate, ast.Lambda):
            conjuncts(predicate.body)
        domains = {}
        for condition in conditions:
            if (isinstance(condition, ast.Compare) and isinstance(condition.left, ast.Name)
                    and len(condition.ops) == 1 and isinstance(condition.ops[0], ast.In)):
                domains.setdefault(condition.left.id, condition.comparators[0])
        if any(variable not in domains for variable in names):
            raise ValueError('Each quantified variable must have a finite domain (x in values).')
        arguments = ast.arguments(posonlyargs=[], args=[ast.arg(arg=n) for n in names],
                                  kwonlyargs=[], kw_defaults=[], defaults=[])
        if isinstance(body, ast.Constant) and body.value is None:
            result = ast.Name(id=names[0], ctx=ast.Load()) if len(names) == 1 else ast.Tuple(
                elts=[ast.Name(id=n, ctx=ast.Load()) for n in names], ctx=ast.Load())
            body = ast.Lambda(args=arguments, body=result)
        args = [ast.List(elts=[domains[n] for n in names], ctx=ast.Load()), predicate, body]
        if name == 'robo_the':
            helper = '_definite_description'
        elif name == 'robo_set_comprehension':
            helper = '_set_comprehension'
        else:
            helper = '_quantifier'
            args.insert(0, ast.Constant(name.removeprefix('robo_')))
        return ast.Call(func=ast.Name(id=helper, ctx=ast.Load()), args=args, keywords=[])


def _guard_parts(text: str) -> list[str]:
    depth = 0
    start = 0
    parts = []
    for token in tokenize_expression(text):
        if token.kind in {'(', '[', '{', '[|', '(|'}:
            depth += 1
        elif token.kind in {')', ']', '}', '|]', '|)'}:
            depth -= 1
        elif token.kind == '/\\' and depth == 0:
            parts.append(text[start:token.position].strip())
            start = token.position + (3 if text[token.position:].startswith('and') else 2)
    parts.append(text[start:].strip())
    return parts
