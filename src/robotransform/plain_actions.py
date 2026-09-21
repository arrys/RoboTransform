"""Compile the action comparison profile to Python without runtime dependencies.

This deliberately bounded backend rejects unsupported expression forms instead
of silently substituting Python semantics for RoboChart runtime operations.
"""
import ast

from robotransform.aadl import Assignment, CallOperation, If, Receive, ResetClock, Send, Sequence, Skip, Wait
from robotransform.expressions.syntax import expression_to_python_ast


def compile_plain_action_function(actions):
    """Return execute(state, operations=None), mutating ordinary dictionaries.

    state contains variables, ports (FIFO lists), time and resets. Operations
    maps names to callables. No imports or external runtime helpers are emitted.
    """
    lines = ['def execute(state, operations=None):',
             '    variables = state["variables"]', '    ports = state["ports"]',
             '    operations = {} if operations is None else operations']
    counter = 0

    def fresh():
        nonlocal counter
        counter += 1
        return f'_v{counter}'

    def write(indent, line):
        lines.append(indent + line)

    def save(indent, value):
        name = fresh()
        write(indent, f'{name} = {value}')
        return name

    def index(receiver, node, indent):
        value = expression(node, indent)
        write(indent, f'if isinstance({receiver}, (list, tuple, str)):')
        write(indent + '    ', f'if isinstance({value}, int) and not isinstance({value}, bool):')
        write(indent + '        ', f'if {value} < 1:')
        write(indent + '            ', "raise IndexError('The sequence index must be greater than zero.')")
        write(indent + '        ', f'{value} -= 1')
        return value

    def selection(node, indent):
        receiver = expression(node.value, indent)
        indices = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
        for part in indices[:-1]:
            key = index(receiver, part, indent)
            receiver = save(indent, f'{receiver}[{key}]')
        return receiver, index(receiver, indices[-1], indent)

    def expression(node, indent):
        if isinstance(node, ast.Constant):
            return save(indent, repr(node.value))
        if isinstance(node, ast.Name):
            return save(indent, f'variables[{node.id!r}]')
        if isinstance(node, ast.Subscript):
            receiver, key = selection(node, indent)
            return save(indent, f'{receiver}[{key}]')
        if isinstance(node, ast.Attribute):
            receiver = expression(node.value, indent)
            return save(indent, f'getattr({receiver}, {node.attr!r})')
        if isinstance(node, ast.BinOp):
            left, right = expression(node.left, indent), expression(node.right, indent)
            result = ast.BinOp(ast.Name(left, ast.Load()), node.op, ast.Name(right, ast.Load()))
            return save(indent, ast.unparse(result))
        if isinstance(node, ast.UnaryOp):
            operand = expression(node.operand, indent)
            return save(indent, ast.unparse(ast.UnaryOp(node.op, ast.Name(operand, ast.Load()))))
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = expression(node.left, indent), expression(node.comparators[0], indent)
            return save(indent, ast.unparse(ast.Compare(ast.Name(left, ast.Load()), node.ops,
                                                       [ast.Name(right, ast.Load())])))
        if isinstance(node, ast.BoolOp):
            result = expression(node.values[0], indent)
            for value in node.values[1:]:
                condition = result if isinstance(node.op, ast.And) else f'not {result}'
                write(indent, f'if {condition}:')
                next_value = expression(value, indent + '    ')
                write(indent + '    ', f'{result} = {next_value}')
            return result
        if isinstance(node, ast.IfExp):
            condition = expression(node.test, indent)
            result = fresh()
            write(indent, f'if {condition}:')
            yes = expression(node.body, indent + '    ')
            write(indent + '    ', f'{result} = {yes}')
            write(indent, 'else:')
            no = expression(node.orelse, indent + '    ')
            write(indent + '    ', f'{result} = {no}')
            return result
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = [ast.Name(expression(item, indent), ast.Load()) for item in node.elts]
            result = ast.Set(values) if isinstance(node, ast.Set) else type(node)(values, ast.Load())
            return save(indent, ast.unparse(result))
        raise ValueError(f'Unsupported expression in plain action export: {ast.dump(node)}')

    def value(source, indent):
        return expression(expression_to_python_ast(source).body, indent)

    def assign(target, rhs, indent):
        node = expression_to_python_ast(target).body
        if isinstance(node, ast.Name):
            write(indent, f'variables[{node.id!r}] = {rhs}')
        elif isinstance(node, ast.Subscript):
            receiver, key = selection(node, indent)
            write(indent, f'{receiver}[{key}] = {rhs}')
        elif isinstance(node, ast.Attribute):
            receiver = expression(node.value, indent)
            write(indent, f'setattr({receiver}, {node.attr!r}, {rhs})')
        else:
            raise ValueError(f'Unsupported plain assignment target: {target}')

    def emit(items, indent):
        if not items:
            write(indent, 'pass')
        for action in items:
            if action.deadline is not None:
                deadline = save(indent, f'float({value(action.deadline, indent)})')
                started = save(indent, 'state["time"]')
            if isinstance(action, Assignment):
                assign(action.target, value(action.value, indent), indent)
            elif isinstance(action, (Send, Receive)):
                payload = value(action.value, indent) if isinstance(action, Send) and action.value is not None else 'None'
                write(indent, f'if {action.port!r} not in ports:')
                write(indent + '    ', f'raise ValueError("The event port {action.port!r} does not exist.")')
                if isinstance(action, Send):
                    write(indent, f'ports[{action.port!r}].append({payload})')
                else:
                    received = save(indent, f'ports[{action.port!r}].pop(0) if ports[{action.port!r}] else None')
                    assign(action.target, received, indent)
            elif isinstance(action, CallOperation):
                args = [value(argument, indent) for argument in action.arguments]
                operation = save(indent, f'operations.get({action.name.replace("::", "__")!r})')
                write(indent, f'if not callable({operation}):')
                write(indent + '    ', "raise ValueError('The operation is not bound.')")
                write(indent, f'{operation}({", ".join(args)})')
            elif isinstance(action, Wait):
                duration = save(indent, f'float({value(action.duration, indent)})')
                write(indent, f'if {duration} < 0:')
                write(indent + '    ', "raise ValueError('The duration must not be negative.')")
                write(indent, f'state["time"] += {duration}')
            elif isinstance(action, ResetClock):
                write(indent, f'state["resets"][{action.name!r}] = state["time"]')
            elif isinstance(action, If):
                condition = value(action.condition, indent)
                write(indent, f'if {condition}:')
                emit(action.then_actions, indent + '    ')
                if action.else_actions:
                    write(indent, 'else:')
                    emit(action.else_actions, indent + '    ')
            elif isinstance(action, Sequence):
                emit(action.actions, indent)
            elif isinstance(action, Skip):
                write(indent, 'pass')
            else:
                raise ValueError(f'Unsupported plain action: {type(action).__name__}')
            if action.deadline is not None:
                write(indent, f'if state["time"] - {started} > {deadline}:')
                write(indent + '    ', "raise TimeoutError('The action exceeded its deadline.')")

    emit(list(actions), '    ')
    return '\n'.join(lines) + '\n'
