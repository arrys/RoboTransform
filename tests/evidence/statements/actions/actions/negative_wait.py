def execute(_ctx):
    _ctx.clock.sleep(float((lambda _env: -1)(_ctx._expression_names())))
