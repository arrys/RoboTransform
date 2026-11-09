def execute(_ctx):
    if (lambda _env: False)(_ctx._expression_names()):
        _ctx._invoke('missingOperation', [])
