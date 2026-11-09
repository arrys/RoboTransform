def execute(_ctx):
    if (lambda _env: True)(_ctx._expression_names()):
        if (lambda _env: False)(_ctx._expression_names()):
            (lambda _ctx, _value: _ctx._set_variable('x', _value))(_ctx, (lambda _env: 1)(_ctx._expression_names()))
        else:
            (lambda _ctx, _value: _ctx._set_variable('x', _value))(_ctx, (lambda _env: 2)(_ctx._expression_names()))
    else:
        (lambda _ctx, _value: _ctx._set_variable('x', _value))(_ctx, (lambda _env: 3)(_ctx._expression_names()))
