def execute(_ctx):
    _deadline_0 = float((lambda _env: 2)(_ctx._expression_names()))
    _started_0 = _ctx.clock.now()
    _ctx.clock.sleep(float((lambda _env: 1)(_ctx._expression_names())))
    _ctx.clock.sleep(float((lambda _env: 2)(_ctx._expression_names())))
    if _ctx.clock.now() - _started_0 > _deadline_0:
        raise TimeoutError('The action exceeded its deadline.')
