from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Callable, Sequence


class ExpressionSyntaxError(ValueError):
    """Raised when a RoboChart expression cannot be parsed."""


class ActionSyntaxError(ExpressionSyntaxError):
    """Raised when a RoboChart action cannot be parsed."""


@dataclass(frozen=True)
class Token:
    kind: str
    value: object
    position: int


_KEYWORDS = {
    "as",
    "cat",
    "else",
    "end",
    "exists",
    "exists1",
    "false",
    "forall",
    "from",
    "iff",
    "if",
    "in",
    "inverse",
    "is",
    "lambda",
    "let",
    "not",
    "real",
    "result",
    "since",
    "sinceEntry",
    "the",
    "then",
    "to",
    "transpose",
    "true",
}

_TOKEN_RE = re.compile(
    r"""
    (?P<space>\s+)
  | (?P<comment>//[^\r\n]*|/\*[\s\S]*?\*/)
  | (?P<float>\d+\.\d+)
  | (?P<int>\d+)
  | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<escaped>\^[A-Za-z_][A-Za-z0-9_]*)
  | (?P<symbol>\(\||\|\)|\[\||\|\]|\<\>|\=\=|\!\=|\>\=|\<\=|\=\>|\:\:|\/\\|\\\/|[(){}\[\],.;:@+\-*/%^=<>|?!#])
  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)
    """,
    re.VERBOSE,
)


def tokenize_expression(source: str) -> list[Token]:
    tokens: list[Token] = []
    position = 0
    while position < len(source):
        match = _TOKEN_RE.match(source, position)
        if not match:
            raise ExpressionSyntaxError(f"Unexpected character at {position}: {source[position]!r}")
        position = match.end()
        kind = match.lastgroup
        text = match.group()
        if kind in {"space", "comment"}:
            continue
        if kind == 'escaped':
            tokens.append(Token('ID', text[1:], match.start()))
            continue
        if kind == "id":
            lower = text.lower()
            if text in {"and", "or"}:
                operator = "/\\" if text == "and" else "\\/"
                tokens.append(Token(operator, operator, match.start()))
            elif lower == "true":
                tokens.append(Token("BOOL", True, match.start()))
            elif lower == "false":
                tokens.append(Token("BOOL", False, match.start()))
            elif text in _KEYWORDS:
                tokens.append(Token(text, text, match.start()))
            else:
                tokens.append(Token("ID", text, match.start()))
            continue
        if kind == "int":
            tokens.append(Token("INT", int(text), match.start()))
            continue
        if kind == "float":
            tokens.append(Token("FLOAT", float(text), match.start()))
            continue
        if kind == "string":
            tokens.append(Token("STRING", ast.literal_eval(text), match.start()))
            continue
        tokens.append(Token(text, text, match.start()))
    tokens.append(Token("EOF", "", len(source)))
    return tokens


@dataclass(frozen=True)
class TypeName:
    name: str

    def to_python_ast(self) -> ast.expr:
        if not re.fullmatch(r'[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*', self.name):
            return _helper_call('robo_type', [ast.Constant(self.name)])
        return _qualified_name_ast(self.name)


@dataclass(frozen=True)
class VariableDecl:
    name: str
    type: TypeName


class Expr:
    def to_python_ast(self) -> ast.expr:
        raise NotImplementedError

    def to_python_source(self) -> str:
        return ast.unparse(ast.fix_missing_locations(ast.Expression(self.to_python_ast())))


@dataclass(frozen=True)
class Literal(Expr):
    value: object

    def to_python_ast(self) -> ast.expr:
        return ast.Constant(self.value)


@dataclass(frozen=True)
class Name(Expr):
    name: str

    def to_python_ast(self) -> ast.expr:
        if self.name == "<>":
            return ast.List(elts=[], ctx=ast.Load())
        return _qualified_name_ast(self.name)


@dataclass(frozen=True)
class TypeLiteral(Expr):
    type_name: str
    literal: str

    def to_python_ast(self) -> ast.expr:
        return ast.Attribute(value=_qualified_name_ast(self.type_name), attr=_python_identifier(self.literal), ctx=ast.Load())


@dataclass(frozen=True)
class UnaryOp(Expr):
    op: str
    operand: Expr

    def to_python_ast(self) -> ast.expr:
        operators = {
            "-": ast.USub(),
            "not": ast.Not(),
        }
        return ast.UnaryOp(op=operators[self.op], operand=self.operand.to_python_ast())


@dataclass(frozen=True)
class BinaryOp(Expr):
    op: str
    left: Expr
    right: Expr

    def to_python_ast(self) -> ast.expr:
        if self.op == "=>":
            return ast.BoolOp(op=ast.Or(), values=[ast.UnaryOp(op=ast.Not(), operand=self.left.to_python_ast()), self.right.to_python_ast()])
        if self.op == "iff":
            return ast.Compare(left=self.left.to_python_ast(), ops=[ast.Eq()], comparators=[self.right.to_python_ast()])
        if self.op in {"/\\", "\\/"}:
            return ast.BoolOp(op=ast.And() if self.op == "/\\" else ast.Or(), values=[self.left.to_python_ast(), self.right.to_python_ast()])
        binary_operators: dict[str, ast.operator] = {
            "+": ast.Add(),
            "-": ast.Sub(),
            "*": ast.Mult(),
            "/": ast.Div(),
            "%": ast.Mod(),
            "cat": ast.Add(),
            "^": ast.Add(),
        }
        return ast.BinOp(left=self.left.to_python_ast(), op=binary_operators[self.op], right=self.right.to_python_ast())


@dataclass(frozen=True)
class Compare(Expr):
    op: str
    left: Expr
    right: Expr

    def to_python_ast(self) -> ast.expr:
        operators: dict[str, ast.cmpop] = {
            "==": ast.Eq(),
            "!=": ast.NotEq(),
            ">": ast.Gt(),
            ">=": ast.GtE(),
            "<": ast.Lt(),
            "<=": ast.LtE(),
            "in": ast.In(),
        }
        return ast.Compare(left=self.left.to_python_ast(), ops=[operators[self.op]], comparators=[self.right.to_python_ast()])


@dataclass(frozen=True)
class Conditional(Expr):
    condition: Expr
    if_expr: Expr
    else_expr: Expr

    def to_python_ast(self) -> ast.expr:
        return ast.IfExp(
            test=self.condition.to_python_ast(),
            body=self.if_expr.to_python_ast(),
            orelse=self.else_expr.to_python_ast(),
        )


@dataclass(frozen=True)
class Let(Expr):
    declarations: tuple[tuple[str, Expr], ...]
    expression: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_let", [ast.Dict(keys=[ast.Constant(name) for name, _ in self.declarations], values=[expr.to_python_ast() for _, expr in self.declarations]), ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=name) for name, _ in self.declarations], kwonlyargs=[], kw_defaults=[], defaults=[]), body=self.expression.to_python_ast())])


@dataclass(frozen=True)
class Quantifier(Expr):
    kind: str
    variables: tuple[VariableDecl, ...]
    predicate: Expr
    such_that: Expr | None = None

    def to_python_ast(self) -> ast.expr:
        helper = {"forall": "robo_forall", "exists": "robo_exists", "exists1": "robo_exists1"}[self.kind]
        args: list[ast.expr] = [_variables_ast(self.variables)]
        if self.such_that is not None:
            args.append(_lambda_for(self.variables, self.such_that))
        else:
            args.append(ast.Constant(None))
        args.append(_lambda_for(self.variables, self.predicate))
        return _helper_call(helper, args)


@dataclass(frozen=True)
class Lambda(Expr):
    variables: tuple[VariableDecl, ...]
    expression: Expr
    such_that: Expr | None = None

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_lambda", [_variables_ast(self.variables),
                            ast.Constant(None) if self.such_that is None else _lambda_for(self.variables, self.such_that),
                            _lambda_for(self.variables, self.expression)])


@dataclass(frozen=True)
class DefiniteDescription(Expr):
    variables: tuple[VariableDecl, ...]
    expression: Expr
    such_that: Expr | None = None

    def to_python_ast(self) -> ast.expr:
        return _helper_call(
            "robo_the",
            [_variables_ast(self.variables), ast.Constant(None) if self.such_that is None else _lambda_for(self.variables, self.such_that), _lambda_for(self.variables, self.expression)],
        )


@dataclass(frozen=True)
class CastOrTypeCheck(Expr):
    op: str
    expression: Expr
    type_name: TypeName

    def to_python_ast(self) -> ast.expr:
        if self.op == "is":
            return ast.Call(func=ast.Name(id="isinstance", ctx=ast.Load()), args=[self.expression.to_python_ast(), self.type_name.to_python_ast()], keywords=[])
        return _helper_call("robo_as", [self.expression.to_python_ast(), self.type_name.to_python_ast()])


@dataclass(frozen=True)
class Attribute(Expr):
    expression: Expr
    member: str

    def to_python_ast(self) -> ast.expr:
        value = self.expression.to_python_ast()
        for part in self.member.split("::"):
            value = ast.Attribute(value=value, attr=_python_identifier(part), ctx=ast.Load())
        return value


@dataclass(frozen=True)
class Index(Expr):
    expression: Expr
    parameters: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        slice_expr: ast.expr
        if len(self.parameters) == 1:
            slice_expr = self.parameters[0].to_python_ast()
        else:
            slice_expr = ast.Tuple(elts=[item.to_python_ast() for item in self.parameters], ctx=ast.Load())
        return ast.Subscript(value=self.expression.to_python_ast(), slice=slice_expr, ctx=ast.Load())


@dataclass(frozen=True)
class Call(Expr):
    expression: Expr
    args: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        return ast.Call(func=self.expression.to_python_ast(), args=[arg.to_python_ast() for arg in self.args], keywords=[])


@dataclass(frozen=True)
class TupleExpr(Expr):
    values: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        return ast.Tuple(elts=[value.to_python_ast() for value in self.values], ctx=ast.Load())


@dataclass(frozen=True)
class SetExpr(Expr):
    values: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        return ast.Set(elts=[value.to_python_ast() for value in self.values])


@dataclass(frozen=True)
class SetRange(Expr):
    start: Expr
    end: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_set_range", [self.start.to_python_ast(), self.end.to_python_ast()])


@dataclass(frozen=True)
class SetComprehension(Expr):
    variables: tuple[VariableDecl, ...]
    predicate: Expr | None = None
    expression: Expr | None = None

    def to_python_ast(self) -> ast.expr:
        return _helper_call(
            "robo_set_comprehension",
            [
                _variables_ast(self.variables),
                ast.Constant(None) if self.predicate is None else _lambda_for(self.variables, self.predicate),
                ast.Constant(None) if self.expression is None else _lambda_for(self.variables, self.expression),
            ],
        )


@dataclass(frozen=True)
class RangeExpr(Expr):
    start: Expr
    end: Expr | None
    left_closed: bool
    right_closed: bool

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_range", [self.start.to_python_ast(), ast.Constant(None) if self.end is None else self.end.to_python_ast(), ast.Constant(self.left_closed), ast.Constant(self.right_closed)])


@dataclass(frozen=True)
class RecordExpr(Expr):
    record: str
    fields: tuple[tuple[str, Expr], ...]

    def to_python_ast(self) -> ast.expr:
        return ast.Call(
            func=ast.Name(id=_python_name(self.record), ctx=ast.Load()),
            args=[],
            keywords=[ast.keyword(arg=name, value=value.to_python_ast()) for name, value in self.fields],
        )


@dataclass(frozen=True)
class VectorExpr(Expr):
    rows: tuple[tuple[Expr, ...], ...]

    def to_python_ast(self) -> ast.expr:
        if len(self.rows) == 1:
            return ast.List(elts=[value.to_python_ast() for value in self.rows[0]], ctx=ast.Load())
        return ast.List(elts=[ast.List(elts=[value.to_python_ast() for value in row], ctx=ast.Load()) for row in self.rows], ctx=ast.Load())


@dataclass(frozen=True)
class MatrixUnary(Expr):
    op: str
    value: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call(f"robo_{self.op}", [self.value.to_python_ast()])


@dataclass(frozen=True)
class ClockExpr(Expr):
    op: str
    name: str

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_since_entry" if self.op == "sinceEntry" else "robo_since", [ast.Constant(self.name)])


@dataclass(frozen=True)
class EqualDelim(Expr):
    values: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        return ast.List(elts=[value.to_python_ast() for value in self.values], ctx=ast.Load())


class ExpressionParser:
    def __init__(self, source: str):
        self.source = source
        self.tokens = tokenize_expression(source)
        self.index = 0

    def parse(self) -> Expr:
        expression = self.parse_expression()
        self.expect("EOF")
        return expression

    def parse_expression(self) -> Expr:
        if self.match("forall"):
            return self.parse_quantifier("forall")
        if self.match("exists"):
            return self.parse_quantifier("exists")
        if self.match("exists1"):
            return self.parse_quantifier("exists1")
        if self.match("lambda"):
            return self.parse_lambda()
        return self.parse_iff()

    def parse_quantifier(self, kind: str) -> Quantifier:
        variables = self.parse_variable_declarations()
        such_that = self.parse_optional_such_that()
        self.expect("@")
        return Quantifier(kind, variables, self.parse_expression(), such_that)

    def parse_lambda(self) -> Lambda:
        variables = self.parse_variable_declarations()
        such_that = self.parse_optional_such_that()
        self.expect("@")
        return Lambda(variables, self.parse_expression(), such_that)

    def parse_iff(self) -> Expr:
        return self.parse_left_associative(self.parse_implies, {"iff"})

    def parse_implies(self) -> Expr:
        return self.parse_left_associative(self.parse_or, {"=>"})

    def parse_or(self) -> Expr:
        return self.parse_left_associative(self.parse_and, {"\\/"})

    def parse_and(self) -> Expr:
        return self.parse_left_associative(self.parse_not, {"/\\"})

    def parse_not(self) -> Expr:
        if self.match("not"):
            return UnaryOp("not", self.parse_not())
        return self.parse_comp()

    def parse_comp(self) -> Expr:
        left = self.parse_definite_description()
        while self.current.kind in {"==", "!=", ">", ">=", "<", "<=", "in"}:
            op = str(self.advance().kind)
            left = Compare(op, left, self.parse_definite_description())
        return left

    def parse_definite_description(self) -> Expr:
        if self.match("the"):
            variables = self.parse_variable_declarations()
            such_that = self.parse_optional_such_that()
            self.expect("@")
            return DefiniteDescription(variables, self.parse_definite_description(), such_that)
        return self.parse_let()

    def parse_let(self) -> Expr:
        if not self.match("let"):
            return self.parse_if()
        declarations = []
        while True:
            name = self.expect("ID").value
            self.expect("==")
            declarations.append((str(name), self.parse_expression()))
            if not self.match(","):
                break
        self.expect("@")
        return Let(tuple(declarations), self.parse_let())

    def parse_if(self) -> Expr:
        if not self.match("if"):
            return self.parse_typed()
        condition = self.parse_expression()
        self.expect("then")
        if_expr = self.parse_expression()
        self.expect("else")
        else_expr = self.parse_expression()
        self.expect("end")
        return Conditional(condition, if_expr, else_expr)

    def parse_typed(self) -> Expr:
        expression = self.parse_plus_minus()
        if self.current.kind in {"as", "is"}:
            op = str(self.advance().kind)
            return CastOrTypeCheck(op, expression, self.parse_type_name())
        return expression

    def parse_plus_minus(self) -> Expr:
        return self.parse_left_associative(self.parse_mult_div_mod, {"+", "-"})

    def parse_mult_div_mod(self) -> Expr:
        return self.parse_left_associative(self.parse_cat, {"*", "/", "%"})

    def parse_cat(self) -> Expr:
        return self.parse_left_associative(self.parse_neg, {"cat", "^"})

    def parse_neg(self) -> Expr:
        if self.match("-"):
            return UnaryOp("-", self.parse_neg())
        return self.parse_postfix()

    def parse_postfix(self) -> Expr:
        expression = self.parse_atomic()
        while True:
            if self.match("("):
                args = self.parse_optional_expression_list(")")
                expression = Call(expression, args)
                continue
            if self.match("["):
                parameters = self.parse_expression_list("]")
                expression = Index(expression, parameters)
                continue
            if self.match("."):
                expression = Attribute(expression, self.parse_qualified_name())
                continue
            return expression

    def parse_atomic(self) -> Expr:
        token = self.current
        if self.match("INT", "FLOAT", "STRING", "BOOL"):
            return Literal(token.value)
        if self.match("result", "to", "from", "real"):
            return Name(str(token.kind))
        if self.match("<>"):
            return Name("<>")
        if self.match("since", "sinceEntry"):
            op = str(token.kind)
            self.expect("(")
            name = self.parse_qualified_name()
            self.expect(")")
            return ClockExpr(op, name)
        if self.match("inverse", "transpose"):
            op = str(token.kind)
            self.expect("(")
            value = self.parse_expression()
            self.expect(")")
            return MatrixUnary(op, value)
        if self.match("<"):
            values: tuple[Expr, ...] = ()
            if not self.match(">"):
                sequence_values = [self.parse_typed()]
                while self.match(","):
                    sequence_values.append(self.parse_typed())
                self.expect(">")
                values = tuple(sequence_values)
            return EqualDelim(values)
        if self.current.kind == "ID":
            return self.parse_ref_or_record_or_type_literal()
        if self.match("("):
            start = self.parse_expression()
            if self.match(","):
                end = self.parse_expression() if self.current.kind not in {"]", ")"} else None
                right_closed = self.match("]")
                if not right_closed:
                    self.expect(")")
                return RangeExpr(start, end, left_closed=False, right_closed=right_closed)
            self.expect(")")
            return start
        if self.match("["):
            start = self.parse_expression()
            self.expect(",")
            end = self.parse_expression() if self.current.kind not in {"]", ")"} else None
            right_closed = self.match("]")
            if not right_closed:
                self.expect(")")
            return RangeExpr(start, end, left_closed=True, right_closed=right_closed)
        if self.match("{"):
            return self.parse_set_body()
        if self.match("[|"):
            return self.parse_vector_or_matrix_body()
        if self.match("(|"):
            values = self.parse_optional_expression_list("|)")
            return TupleExpr(values)
        raise self.error(f"Unexpected token {token.kind!r}")

    def parse_ref_or_record_or_type_literal(self) -> Expr:
        name = self.parse_qualified_name()
        if self.match("::"):
            return TypeLiteral(name, self.parse_qualified_name())
        if self.match("(|"):
            fields: list[tuple[str, Expr]] = []
            if not self.match("|)"):
                while True:
                    field = self.parse_qualified_name()
                    self.expect("=")
                    fields.append((field, self.parse_expression()))
                    if self.match("|)"):
                        break
                    self.expect(",")
            return RecordExpr(name, tuple(fields))
        return Name(name)

    def parse_set_body(self) -> Expr:
        if self.match("}"):
            return SetExpr(())
        if self.looks_like_variable_decl():
            variables = self.parse_variable_declarations()
            predicate = None
            expression = None
            if self.match("|"):
                predicate = self.parse_expression()
            if self.match("@"):
                expression = self.parse_expression()
            self.expect("}")
            return SetComprehension(variables, predicate, expression)
        first = self.parse_expression()
        if self.match("to"):
            end = self.parse_expression()
            self.expect("}")
            return SetRange(first, end)
        values = [first]
        while self.match(","):
            values.append(self.parse_expression())
        self.expect("}")
        return SetExpr(tuple(values))

    def parse_vector_or_matrix_body(self) -> Expr:
        rows = [self.parse_row()]
        while self.match(";"):
            rows.append(self.parse_row())
        self.expect("|]")
        return VectorExpr(tuple(rows))

    def parse_row(self) -> tuple[Expr, ...]:
        values = [self.parse_expression()]
        while self.match(","):
            values.append(self.parse_expression())
        return tuple(values)

    def parse_variable_declarations(self) -> tuple[VariableDecl, ...]:
        variables = [self.parse_variable_declaration()]
        while self.match(","):
            variables.append(self.parse_variable_declaration())
        return tuple(variables)

    def parse_variable_declaration(self) -> VariableDecl:
        name = str(self.expect("ID").value)
        self.expect(":")
        return VariableDecl(name, self.parse_type_name())

    def parse_optional_such_that(self) -> Expr | None:
        if self.match("|"):
            return self.parse_expression()
        return None

    def parse_type_name(self) -> TypeName:
        start = self.index

        def atom():
            if self.match("("):
                relation()
                self.expect(")")
                return
            if self.match("?"):
                self.expect("ID")
                return
            if self.current.kind not in {"ID", "real"}:
                raise self.error("Expected type")
            self.advance()
            while self.match("::"):
                self.expect("ID")
            # Type constructors contain nested types and atomic dimensions.
            # Retain their complete spelling, including extension constructors.
            pairs = {"(": ")", "[": "]", "{": "}"}
            if self.current.kind in pairs:
                closing = [pairs[self.advance().kind]]
                while closing:
                    token = self.advance()
                    if token.kind == "EOF":
                        raise ExpressionSyntaxError("Unclosed type constructor")
                    if token.kind in pairs:
                        closing.append(pairs[token.kind])
                    elif token.kind == closing[-1]:
                        closing.pop()

        def product():
            atom()
            while self.match("*"):
                atom()

        def function():
            product()
            if self.current.kind == "-" and self.peek().kind == ">":
                self.advance()
                self.advance()
                function()

        def relation():
            function()
            if self.current.kind == "<" and self.peek().kind == "-" and self.peek(2).kind == ">":
                self.advance()
                self.advance()
                self.advance()
                relation()

        relation()
        return TypeName(_join_type_tokens([_token_text(t) for t in self.tokens[start:self.index]]))

    def parse_qualified_name(self) -> str:
        parts = [str(self.expect("ID").value)]
        while self.match("::"):
            parts.append(str(self.expect("ID").value))
        return "::".join(parts)

    def parse_expression_list(self, terminator: str) -> tuple[Expr, ...]:
        values = [self.parse_expression()]
        while self.match(","):
            values.append(self.parse_expression())
        self.expect(terminator)
        return tuple(values)

    def parse_optional_expression_list(self, terminator: str) -> tuple[Expr, ...]:
        if self.match(terminator):
            return ()
        return self.parse_expression_list(terminator)

    def parse_left_associative(self, operand: Callable[[], Expr], operators: set[str]) -> Expr:
        expression = operand()
        while self.current.kind in operators:
            op = str(self.advance().kind)
            expression = BinaryOp(op, expression, operand())
        return expression

    def looks_like_variable_decl(self) -> bool:
        return self.current.kind == "ID" and self.peek().kind == ":"

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def peek(self, offset: int = 1) -> Token:
        return self.tokens[self.index + offset]

    def advance(self) -> Token:
        token = self.current
        self.index += 1
        return token

    def match(self, *kinds: str) -> bool:
        if self.current.kind in kinds:
            self.advance()
            return True
        return False

    def expect(self, kind: str) -> Token:
        if self.current.kind != kind:
            raise self.error(f"Expected {kind!r}, got {self.current.kind!r}")
        return self.advance()

    def error(self, message: str) -> ExpressionSyntaxError:
        return ExpressionSyntaxError(f"{message} at position {self.current.position} in {self.source!r}")


class ActionStmt:
    def to_python_ast(self) -> ast.expr:
        raise NotImplementedError

    def to_python_source(self) -> str:
        return ast.unparse(ast.fix_missing_locations(ast.Expression(self.to_python_ast())))


@dataclass(frozen=True)
class ActionBlock(ActionStmt):
    statements: tuple[ActionStmt, ...]

    def to_python_ast(self) -> ast.expr:
        if len(self.statements) == 1:
            return self.statements[0].to_python_ast()
        return _helper_call(
            "robo_seq",
            [ast.List(elts=[statement.to_python_ast() for statement in self.statements], ctx=ast.Load())],
        )


@dataclass(frozen=True)
class VariableTarget:
    base: str
    steps: tuple[tuple[str, object], ...] = ()

    def to_python_ast(self) -> ast.expr:
        value: ast.expr = _qualified_name_ast(self.base)
        for kind, step in self.steps:
            if kind == "attr":
                for part in str(step).split("::"):
                    value = ast.Attribute(value=value, attr=_python_identifier(part), ctx=ast.Load())
                continue
            if kind == "index":
                parameters = tuple(step)
                slice_expr: ast.expr
                if len(parameters) == 1:
                    slice_expr = parameters[0].to_python_ast()
                else:
                    slice_expr = ast.Tuple(elts=[item.to_python_ast() for item in parameters], ctx=ast.Load())
                value = ast.Subscript(value=value, slice=slice_expr, ctx=ast.Load())
                continue
            raise ValueError(f"Unsupported target step {kind!r}")
        return value

    def to_python_source(self) -> str:
        return ast.unparse(ast.fix_missing_locations(ast.Expression(self.to_python_ast())))


@dataclass(frozen=True)
class AssignmentStmt(ActionStmt):
    target: VariableTarget
    value: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_assign", [ast.Constant(self.target.to_python_source()), self.value.to_python_ast()])


@dataclass(frozen=True)
class CommunicationStmtExpr(ActionStmt):
    event: str
    mode: str = "send"
    value: Expr | None = None

    def to_python_ast(self) -> ast.expr:
        helper = {"send": "robo_send", "receive": "robo_receive", "sync": "robo_sync"}[self.mode]
        args = [_qualified_name_ast(self.event)]
        if self.value is not None:
            args.append(self.value.to_python_ast())
        return _helper_call(helper, args)


@dataclass(frozen=True)
class CallStmt(ActionStmt):
    operation: str
    args: tuple[Expr, ...]

    def to_python_ast(self) -> ast.expr:
        return ast.Call(func=_qualified_name_ast(self.operation), args=[arg.to_python_ast() for arg in self.args], keywords=[])


@dataclass(frozen=True)
class SkipStmt(ActionStmt):
    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_skip", [])


@dataclass(frozen=True)
class WaitStmt(ActionStmt):
    duration: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_wait", [self.duration.to_python_ast()])


@dataclass(frozen=True)
class ClockResetStmt(ActionStmt):
    clock: str

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_reset", [ast.Constant(self.clock)])


@dataclass(frozen=True)
class IfStmtExpr(ActionStmt):
    condition: Expr
    then_action: ActionBlock
    else_action: ActionBlock | None = None

    def to_python_ast(self) -> ast.expr:
        args: list[ast.expr] = [
            self.condition.to_python_ast(),
            ast.Lambda(
                args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]),
                body=self.then_action.to_python_ast(),
            ),
        ]
        if self.else_action is None:
            args.append(ast.Constant(None))
        else:
            args.append(
                ast.Lambda(
                    args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]),
                    body=self.else_action.to_python_ast(),
                )
            )
        return _helper_call("robo_if", args)


@dataclass(frozen=True)
class TimedStmt(ActionStmt):
    statement: ActionStmt
    deadline: Expr

    def to_python_ast(self) -> ast.expr:
        return _helper_call("robo_deadline", [self.statement.to_python_ast(), self.deadline.to_python_ast()])


class ActionParser(ExpressionParser):
    def parse(self) -> ActionBlock:
        statement = self.parse_statement_list({"EOF"})
        self.expect("EOF")
        return statement

    def parse_statement_list(self, terminators: set[str]) -> ActionBlock:
        statements = [self.parse_end_statement()]
        while self.match(";"):
            if self.current.kind in terminators:
                break
            statements.append(self.parse_end_statement())
        return ActionBlock(tuple(statements))

    def parse_end_statement(self) -> ActionStmt:
        statement = self.parse_basic_statement()
        if self.current.kind == "<" and self.peek().kind == "{":
            self.advance()
            self.advance()
            deadline = self.parse_expression()
            self.expect("}")
            return TimedStmt(statement, deadline)
        return statement

    def parse_basic_statement(self) -> ActionStmt:
        if self.match("if"):
            return self.parse_if_statement()
        if self.current.kind == "ID" and self.current.value == "skip":
            self.advance()
            return SkipStmt()
        if self.current.kind == "ID" and self.current.value == "wait":
            self.advance()
            self.expect("(")
            duration = self.parse_expression()
            self.expect(")")
            return WaitStmt(duration)
        if self.match("#"):
            return ClockResetStmt(self.parse_qualified_name())
        if self.match("("):
            statement = self.parse_statement_list({")"})
            self.expect(")")
            return statement
        return self.parse_assignment_or_communication_or_call()

    def parse_if_statement(self) -> IfStmtExpr:
        condition = self.parse_expression()
        self.expect("then")
        then_action = self.parse_statement_list({"else", "end"})
        else_action = None
        if self.match("else"):
            else_action = self.parse_statement_list({"end"})
        self.expect("end")
        return IfStmtExpr(condition, then_action, else_action)

    def parse_assignment_or_communication_or_call(self) -> ActionStmt:
        save = self.index
        try:
            target = self.parse_variable_selection()
            if self.match("="):
                return AssignmentStmt(target, self.parse_expression())
        except ExpressionSyntaxError:
            pass
        self.index = save
        return self.parse_communication_or_call()

    def parse_variable_selection(self) -> VariableTarget:
        base = self.parse_qualified_name()
        steps: list[tuple[str, object]] = []
        while True:
            if self.match("."):
                steps.append(("attr", self.parse_qualified_name()))
                continue
            if self.match("["):
                steps.append(("index", self.parse_expression_list("]")))
                continue
            return VariableTarget(base, tuple(steps))

    def parse_communication_or_call(self) -> ActionStmt:
        if self.current.kind == "ID" and self.current.value == "send":
            self.advance()
        event = self.parse_qualified_name()
        if self.match("("):
            return CallStmt(event, self.parse_optional_expression_list(")"))
        if self.match("!"):
            return CommunicationStmtExpr(event, "send", self.parse_expression())
        if self.match("?"):
            return CommunicationStmtExpr(event, "receive", Name(self.parse_qualified_name()))
        if self.match("."):
            return CommunicationStmtExpr(event, "sync", self.parse_expression())
        return CommunicationStmtExpr(event)

    def error(self, message: str) -> ActionSyntaxError:
        return ActionSyntaxError(f"{message} at position {self.current.position} in {self.source!r}")


def parse_expression(source: str) -> Expr:
    return ExpressionParser(source).parse()


def parse_action(source: str) -> ActionBlock:
    return ActionParser(source).parse()


def expression_to_python_ast(source_or_expr: str | Expr) -> ast.Expression:
    expression = parse_expression(source_or_expr) if isinstance(source_or_expr, str) else source_or_expr
    return ast.fix_missing_locations(ast.Expression(expression.to_python_ast()))


def action_to_python_ast(source_or_action: str | ActionStmt) -> ast.Expression:
    action = parse_action(source_or_action) if isinstance(source_or_action, str) else source_or_action
    return ast.fix_missing_locations(ast.Expression(action.to_python_ast()))


def expression_to_python_source(source_or_expr: str | Expr) -> str:
    return ast.unparse(expression_to_python_ast(source_or_expr))


def action_to_python_source(source_or_action: str | ActionStmt) -> str:
    return ast.unparse(action_to_python_ast(source_or_action))


def _helper_call(name: str, args: Sequence[ast.expr]) -> ast.Call:
    return ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=list(args), keywords=[])


def _lambda_for(variables: Sequence[VariableDecl], expression: Expr) -> ast.Lambda:
    return ast.Lambda(
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=variable.name) for variable in variables], kwonlyargs=[], kw_defaults=[], defaults=[]),
        body=expression.to_python_ast(),
    )


def _variables_ast(variables: Sequence[VariableDecl]) -> ast.List:
    return ast.List(
        elts=[
            ast.Tuple(elts=[ast.Constant(variable.name), ast.Constant(variable.type.name)], ctx=ast.Load())
            for variable in variables
        ],
        ctx=ast.Load(),
    )


def _qualified_name_ast(name: str) -> ast.expr:
    return ast.Name(id=_python_name(name), ctx=ast.Load())


def _python_name(name: str) -> str:
    return "__".join(_python_identifier(part) for part in name.split("::"))


def _python_identifier(name: str) -> str:
    clean = re.sub(r"\W", "_", name)
    if not clean or clean[0].isdigit():
        clean = f"_{clean}"
    return clean


def _token_text(token: Token) -> str:
    if token.kind in {"ID", "INT", "FLOAT", "STRING", "BOOL"}:
        return repr(token.value) if token.kind == "STRING" else str(token.value)
    return str(token.value)


def _join_type_tokens(parts: Sequence[str]) -> str:
    compact = "".join(parts)
    return re.sub(r"<->|->", lambda match: f" {match.group()} ", compact)
