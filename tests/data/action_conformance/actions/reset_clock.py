def execute(_ctx):
    _ctx.clock.sleep(float((lambda _env: 2)(_ctx._expression_names())))
    _ctx._reset_clock('timer')
    _ctx.clock.sleep(float((lambda _env: 3)(_ctx._expression_names())))
