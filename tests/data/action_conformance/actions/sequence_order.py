def execute(_ctx):
    (lambda _ctx, _value: _ctx._set_variable('x', _value))(_ctx, (lambda _env: _env['x'] + 1)(_ctx._expression_names()))
    (lambda _ctx, _value: _ctx._set_variable('y', _value))(_ctx, (lambda _env: _env['x'] + 1)(_ctx._expression_names()))
