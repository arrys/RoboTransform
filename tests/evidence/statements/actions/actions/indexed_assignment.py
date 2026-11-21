def execute(_ctx):
    (lambda _ctx, _value: _ctx._set_item((lambda _env: _env['modelScore'])(_ctx._expression_names()), (lambda _env: _env['model'])(_ctx._expression_names()), _value))(_ctx, (lambda _env: _env['robo_get_item'](_env['modelScore'], _env['model']) + 1)(_ctx._expression_names()))
