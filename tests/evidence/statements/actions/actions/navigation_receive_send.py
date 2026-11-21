def execute(_ctx):
    _ctx._send('get_directions', None)
    _ctx._receive('directions', lambda _ctx, _value: _ctx._set_variable('directions_var', _value))
    _ctx._send('spinConfig', (lambda _env: _env['directions_var'])(_ctx._expression_names()))
