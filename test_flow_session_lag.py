#!/usr/bin/env python3
"""The flow read-back must fail the signals run when flow_signal.json lags the session the signals show.

13 December 2026: every close-build failed, flow_signal.json stayed on the 10th while prices moved on to the 13th,
and nothing failed. The close-build gates only cover the build that runs; this is the read-back.

Run: python3 test_flow_session_lag.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import signals_gen as sg  # noqa: E402


def check(last, need):
    msg, code = sg.flow_session_check(last, need)
    assert code in (0, 1), code
    if code == 1:
        assert isinstance(msg, str) and msg, 'a failing check must carry a message'
    return msg, code


def main():
    # the 13 December case: the flow file is two sessions behind the prices, and both dates are named
    msg, code = check('2026-12-10', '2026-12-13')
    assert code == 1, (code, msg)
    assert '2026-12-10' in msg and '2026-12-13' in msg, msg

    # current state: the flow file is on the newest session the signals show
    assert check('2026-12-14', '2026-12-14')[1] == 0

    # a flow file ahead of the store is not a lag
    assert check('2026-12-15', '2026-12-14')[1] == 0

    # no stamp at all still fails, and names the session the signals show
    msg, code = check(None, '2026-12-13')
    assert code == 1 and '2026-12-13' in msg, (code, msg)

    # nothing to compare against is not a failure
    assert check('2026-12-10', None)[1] == 0

    # the call site wires the same check: a lag pauses the flow part and exits non-zero
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'signals_gen.py'), encoding='utf-8').read()
    assert 'flow_msg, flow_code = flow_session_check(flow_last, flow_need)' in src, 'the check must be wired into main()'
    assert 'sys.exit(flow_code)' in src, 'a lag must exit non-zero'
    assert "print('::error::' + flow_msg)" in src, 'the failure must be an annotation in the run log'

    print('flow session lag: ok')


if __name__ == '__main__':
    main()
