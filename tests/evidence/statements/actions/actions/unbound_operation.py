def execute(_ctx):
    _ctx._invoke('switchModel', [(lambda _env: 2)(_ctx._expression_names())])
