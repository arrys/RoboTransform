from __future__ import annotations

from robotransform.aadl import BehaviorAction
from robotransform.names import aadl_name, aadl_qualified_name, source_slice


class BehaviorRenderer:
    def expression_to_aadl(self, expression: object) -> str:
        if expression is None:
            return ""
        cls_name = expression.__class__.__name__
        if isinstance(expression, str):
            return expression.strip()
        if cls_name == "Expression":
            return self.expression_to_aadl(getattr(expression, "expression", None))
        if cls_name == "Iff":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " iff ".join(self.expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Implies":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " => ".join(self.expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Or":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " \\/ ".join(self.expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "And":
            values = [getattr(expression, "left", None), *(getattr(expression, "right", []) or [])]
            return " /\\ ".join(self.expression_to_aadl(value) for value in values if value is not None)
        if cls_name == "Not":
            inner = self.expression_to_aadl(getattr(expression, "exp", None))
            return f"not {inner}" if expression.__dict__.get("not", False) else inner
        if cls_name == "Comp":
            rendered = self.expression_to_aadl(getattr(expression, "left", None))
            for comparison in getattr(expression, "comp", []) or []:
                rendered = f"{rendered} {self.expression_to_aadl(comparison)}"
            return rendered
        if cls_name == "Comparison":
            operator = getattr(expression, "operator", "")
            if operator == "in":
                return f"in {self.expression_to_aadl(getattr(expression, 'set', None))}"
            return f"{operator} {self.expression_to_aadl(getattr(expression, 'right', None))}"
        if cls_name in {"DefiniteDescription", "LetExpression", "IfExpression", "TypedExpression"}:
            rendered_source = source_slice(expression)
            if rendered_source:
                return rendered_source
            for attr in ("expression", "left"):
                value = getattr(expression, attr, None)
                if value is not None:
                    return self.expression_to_aadl(value)
        if cls_name in {"PlusMinus", "MultDivMod", "CatExp"}:
            rendered_source = source_slice(expression)
            if rendered_source:
                return rendered_source
            rendered = self.expression_to_aadl(getattr(expression, "expression", None))
            right = getattr(expression, "right", []) or []
            if right:
                rendered = " ".join([rendered, *[self.expression_to_aadl(item) for item in right]])
            return rendered
        if cls_name == "RangeAndParExp":
            return self.range_or_parenthesized_expression_to_aadl(expression)
        if cls_name == "Neg":
            rendered_source = source_slice(expression)
            if rendered_source:
                return rendered_source
            return self.expression_to_aadl(getattr(expression, "expression", None))
        if cls_name == "Selection":
            rendered = self.expression_to_aadl(getattr(expression, "expression", None))
            for member in getattr(expression, "member", []) or []:
                rendered = f"{rendered}.{aadl_name(member)}"
            return rendered
        if cls_name == "ArrayExp":
            rendered = self.expression_to_aadl(getattr(expression, "expression", None))
            parameters = getattr(expression, "parameters", []) or []
            if parameters:
                rendered = f"{rendered}[{', '.join(self.expression_to_aadl(param) for param in parameters)}]"
            return rendered
        if cls_name == "CallExp":
            rendered = self.expression_to_aadl(getattr(expression, "expression", None))
            args = getattr(expression, "args", []) or []
            if args:
                rendered = f"{rendered}({', '.join(self.expression_to_aadl(arg) for arg in args)})"
            return rendered
        if cls_name == "RecordExp":
            rendered_source = source_slice(expression)
            if rendered_source:
                return rendered_source
            record = aadl_qualified_name(getattr(expression, "record", ""))
            definitions = ", ".join(
                self.expression_to_aadl(definition)
                for definition in getattr(expression, "definitions", []) or []
            )
            return f"{record} (| {definitions} |)"
        if cls_name == "FieldDefinition":
            field = aadl_qualified_name(getattr(expression, "field", ""))
            value = self.expression_to_aadl(getattr(expression, "value", None))
            return f"{field} = {value}"
        if cls_name == "QualifiedName":
            return aadl_qualified_name(expression)
        if cls_name == "VariableReference":
            return aadl_name(getattr(expression, "name", ""))
        if hasattr(expression, "value"):
            return self.atomic_to_aadl(expression)
        if cls_name == "RefExp":
            ref = getattr(expression, "ref", None) or getattr(expression, "unknown", "")
            return aadl_name(ref)
        if hasattr(expression, "name") and not isinstance(expression.name, list):
            return aadl_name(expression.name)
        if hasattr(expression, "parts"):
            return aadl_qualified_name(expression)
        return str(expression)

    def range_or_parenthesized_expression_to_aadl(self, expression: object) -> str:
        rendered = source_slice(expression)
        if rendered:
            return rendered
        start = getattr(expression, "delimiter_start", "")
        end = getattr(expression, "delimiter_end", "")
        range_start = self.expression_to_aadl(getattr(expression, "range_start", None))
        range_end = getattr(expression, "range_end", None)
        if range_end is None:
            return f"{start}{range_start}{end}"
        return f"{start}{range_start}, {self.expression_to_aadl(range_end)}{end}"

    def atomic_to_aadl(self, expression: object) -> str:
        value = expression.value
        if value is None and hasattr(expression, "expression"):
            nested_expression = expression.expression
            if nested_expression is not None:
                return self.expression_to_aadl(nested_expression)
            rendered = source_slice(expression)
            if rendered:
                return rendered
        if isinstance(value, bool):
            return str(value).lower()
        return str(value)

    def condition_to_aadl(self, condition: object) -> str | None:
        if not condition:
            return None
        if condition.__class__.__name__ == "Else":
            return "else"
        return self.expression_to_aadl(getattr(condition, "expression", condition))

    def communication_to_action(self, communication: object) -> str:
        event = aadl_name(getattr(communication, "event", "event"))
        comm_type = getattr(communication, "type", None)
        if comm_type:
            cls_name = comm_type.__class__.__name__
            if cls_name == "InputType":
                return f"-- receive {event}?{aadl_name(getattr(comm_type, 'parameter', ''))};"
            if cls_name == "OutputType":
                return f"-- send {event}!{self.expression_to_aadl(getattr(comm_type, 'value', None))};"
            if cls_name == "SyncType":
                return f"-- sync {event}.{self.expression_to_aadl(getattr(comm_type, 'value', None))};"
        return f"-- event {event};"

    def action(self, text: str, kind: str = "comment", source: str | None = None) -> BehaviorAction:
        return BehaviorAction(text=text, kind=kind, source=source)

    def variable_selection_to_aadl(self, selection: object) -> str:
        reference = self.expression_to_aadl(getattr(selection, "reference", ""))
        member = getattr(selection, "member", None)
        if member:
            reference = ".".join([reference, *[aadl_name(part) for part in member]])
        parameters = getattr(selection, "parameters", None)
        if parameters:
            rendered = ", ".join(self.expression_to_aadl(param) for param in parameters)
            reference = f"{reference}[{rendered}]"
        return reference

    def statement_to_actions(self, statement: object) -> list[BehaviorAction]:
        if not statement:
            return []
        cls_name = statement.__class__.__name__
        if cls_name == "Statement":
            actions: list[BehaviorAction] = []
            for item in getattr(statement, "statements", []) or []:
                actions.extend(self.statement_to_actions(item))
            return actions
        if cls_name == "EndStatement":
            for attr in ("statement", "stmt", "action", "communication", "operation", "left"):
                value = getattr(statement, attr, None)
                if value is not None:
                    actions = self.statement_to_actions(value)
                    if getattr(statement, "deadline", None):
                        deadline = self.expression_to_aadl(statement.deadline)
                        for action in actions:
                            action.deadline = deadline
                        actions.append(self.action(
                            f"-- action deadline: {deadline};",
                            "deadline",
                        ))
                    return actions
            return []
        if cls_name == "BasicStatement":
            for attr in ("if_stmt", "assignment", "communication", "skip", "call", "stmt", "wait", "clock_reset"):
                value = getattr(statement, attr, None)
                if value is not None:
                    return self.statement_to_actions(value)
            return []
        if cls_name == "Assignment":
            left = self.variable_selection_to_aadl(getattr(statement, "left", ""))
            right = self.expression_to_aadl(getattr(statement, "right", ""))
            return [self.action(f"{left} := {right};", "assignment")]
        if cls_name == "CommunicationStmt":
            return [self.action(
                self.communication_to_action(getattr(statement, "communication", None)),
                "communication",
            )]
        if cls_name == "Call":
            operation = aadl_name(getattr(statement, "operation", "operation"))
            args = ", ".join(self.expression_to_aadl(arg) for arg in getattr(statement, "args", []) or [])
            return [self.action(f"{operation}({args});", "call")]
        if cls_name == "Skip":
            return [self.action("null;", "null")]
        if cls_name == "Wait":
            return [self.action(f"-- wait({self.expression_to_aadl(getattr(statement, 'duration', None))});", "wait")]
        if cls_name == "ClockReset":
            return [self.action(f"-- reset {aadl_name(getattr(statement, 'clock', ''))};", "clock_reset")]
        if cls_name == "IfStmt":
            condition = self.expression_to_aadl(getattr(statement, "expression", None))
            then_actions = self.statement_to_actions(getattr(statement, "then", None))
            else_actions = self.statement_to_actions(getattr(statement, "else", None))
            return [BehaviorAction(
                text=f"-- if {condition} then ... end;",
                kind="if",
                condition=condition,
                then_actions=then_actions,
                else_actions=else_actions,
            )]
        if hasattr(statement, "communication"):
            return [self.action(self.communication_to_action(statement.communication), "communication")]
        if hasattr(statement, "left") and hasattr(statement, "right"):
            left = self.variable_selection_to_aadl(statement.left)
            right = self.expression_to_aadl(statement.right)
            return [self.action(f"{left} := {right};", "assignment")]
        if hasattr(statement, "operation"):
            operation = aadl_name(statement.operation)
            args = ", ".join(self.expression_to_aadl(arg) for arg in getattr(statement, "args", []) or [])
            return [self.action(f"{operation}({args});", "call")]
        if hasattr(statement, "duration"):
            duration = self.expression_to_aadl(statement.duration)
            return [self.action(f"-- wait({duration});", "wait")]
        if hasattr(statement, "clock"):
            return [self.action(f"-- reset {aadl_name(statement.clock)};", "clock_reset")]
        if hasattr(statement, "expression") and hasattr(statement, "then"):
            condition = self.expression_to_aadl(statement.expression)
            return [BehaviorAction(
                text=f"-- if {condition} then ... end;",
                kind="if",
                condition=condition,
                then_actions=self.statement_to_actions(statement.then),
                else_actions=self.statement_to_actions(getattr(statement, "else", None)),
            )]
        if cls_name in {"NoOp", "NullStatement"}:
            return [self.action("null;", "null")]
        return [self.action(f"-- unsupported action: {cls_name};", "unsupported")]

    def communication_to_source(self, communication: object) -> str:
        event = aadl_name(getattr(communication, "event", "event"))
        comm_type = getattr(communication, "type", None)
        if comm_type:
            cls_name = comm_type.__class__.__name__
            if cls_name == "InputType":
                return f"{event}?{aadl_name(getattr(comm_type, 'parameter', ''))}"
            if cls_name == "OutputType":
                return f"{event}!{self.call_to_source(getattr(comm_type, 'value', None))}"
            if cls_name == "SyncType":
                return f"{event}.{self.call_to_source(getattr(comm_type, 'value', None))}"
        return event

    def call_to_source(self, call: object) -> str:
        if not call:
            return ""
        expression = getattr(call, "expression", None)
        args = getattr(call, "args", []) or []
        name = self.expression_to_aadl(expression)
        if args:
            return f"{name}({', '.join(self.expression_to_aadl(arg) for arg in args)})"
        return name

    def statement_to_source(self, statement: object) -> str:
        if not statement:
            return ""
        cls_name = statement.__class__.__name__
        if cls_name == "Statement":
            return "; ".join(self.statement_to_source(item) for item in getattr(statement, "statements", []) or [])
        if cls_name == "EndStatement":
            value = getattr(statement, "statement", None)
            rendered = self.statement_to_source(value)
            if getattr(statement, "deadline", None):
                return f"{rendered} <{{{self.expression_to_aadl(statement.deadline)}}}"
            return rendered
        if cls_name == "BasicStatement":
            for attr in ("if_stmt", "assignment", "communication", "skip", "call", "stmt", "wait", "clock_reset"):
                value = getattr(statement, attr, None)
                if value is not None:
                    return self.statement_to_source(value)
            return ""
        if cls_name == "CommunicationStmt":
            return self.communication_to_source(getattr(statement, "communication", None))
        if cls_name == "Assignment":
            left = self.variable_selection_to_aadl(getattr(statement, "left", ""))
            right = self.expression_to_aadl(getattr(statement, "right", ""))
            return f"{left} := {right}"
        if cls_name == "Call":
            args = ", ".join(self.expression_to_aadl(arg) for arg in getattr(statement, "args", []) or [])
            return f"{aadl_name(getattr(statement, 'operation', 'operation'))}({args})"
        if cls_name == "Skip":
            return "skip"
        if cls_name == "Wait":
            return f"wait({self.expression_to_aadl(getattr(statement, 'duration', None))})"
        if cls_name == "ClockReset":
            return f"#{aadl_name(getattr(statement, 'clock', ''))}"
        if cls_name == "IfStmt":
            condition = self.expression_to_aadl(getattr(statement, "expression", None))
            then_source = self.statement_to_source(getattr(statement, "then", None))
            else_statement = getattr(statement, "else", None)
            else_source = f" else {self.statement_to_source(else_statement)}" if else_statement else ""
            return f"if {condition} then {then_source}{else_source} end"
        return ""

    def body_action_texts(self, state: object, keyword: str) -> list[BehaviorAction]:
        action_nodes = getattr(state, "actions", []) or []
        structured_actions: list[BehaviorAction] = []
        for action_node in action_nodes:
            node_name = action_node.__class__.__name__
            if keyword == "entry" and node_name != "EntryAction":
                continue
            if keyword == "exit" and node_name != "ExitAction":
                continue
            if keyword == "during" and node_name != "DuringAction":
                continue
            statement = getattr(action_node, "action", None)
            rendered = self.statement_to_source(statement)
            if rendered:
                structured_actions.append(BehaviorAction(
                    text=f"-- {keyword}: {rendered};",
                    kind="comment",
                    source=rendered,
                    nested_actions=self.statement_to_actions(statement),
                ))
        if structured_actions:
            return structured_actions

        body = getattr(state, "body", None)
        elements = body if isinstance(body, list) else getattr(body, "elements", []) if body else []
        texts = [element for element in elements if isinstance(element, str)]
        actions: list[BehaviorAction] = []
        for text in texts:
            for line in text.splitlines():
                stripped = line.strip()
                prefix = f"{keyword} "
                if stripped.startswith(prefix):
                    actions.append(self.action(f"-- {keyword}: {stripped[len(prefix):]};", "comment", stripped))
        return actions

    def state_action_map(self, state_machine: object, keyword: str) -> dict[str, list[BehaviorAction]]:
        actions: dict[str, list[BehaviorAction]] = {}
        for node in getattr(state_machine, "nodes", []) or []:
            if node.__class__.__name__ != "State":
                continue
            name = aadl_name(getattr(node, "name", ""))
            action_texts = self.body_action_texts(node, keyword)
            if action_texts:
                actions[name] = action_texts
        return actions
