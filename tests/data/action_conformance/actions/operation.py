def execute(_ctx):
    _ctx._invoke('switchModel', [(lambda _env: _env['newModel_var'])(_ctx._expression_names())])
