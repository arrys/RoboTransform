def execute(_ctx):
    _ctx._send('processedData', (lambda _env: _env['outputData'])(_ctx._expression_names()))
    (lambda _ctx, _value: _ctx._set_variable('dataToSend', _value))(_ctx, (lambda _env: False)(_ctx._expression_names()))
