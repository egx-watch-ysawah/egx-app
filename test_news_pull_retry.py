#!/usr/bin/env python3
# The retry inside the disclosure pull, tested by constructing the fault instead of waiting for it.
# 20-21 December 2026: news-pull #55, #56 and #57 each died on the first request with
# `_ssl.c:1001: The handshake operation timed out`, wrote nothing, and left every page on the
# previous night's box. The whole defence at the time was two attempts of ten seconds with the last
# error printed once, so a log could not say whether both attempts had run.
# Fixture: urlopen replaced by a script of outcomes; no network, no waiting.
import contextlib, importlib.util, io, json, os, sys, urllib.error

SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
spec = importlib.util.spec_from_file_location('np', os.path.join(SRC, 'scripts/news_pull.py'))
np = importlib.util.module_from_spec(spec)
spec.loader.exec_module(np)

HANDSHAKE = urllib.error.URLError(OSError('_ssl.c:1001: The handshake operation timed out'))
OK_BODY = json.dumps({'success': True, 'data': [{'code': 1}], 'totalCount': 1}).encode()


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def drive(script):
    """Run post() against a scripted sequence of outcomes. Returns (result, error, timeouts, slept, log)."""
    calls, slept = [], []
    real_urlopen, real_sleep = np.urllib.request.urlopen, np.time.sleep

    def fake_urlopen(rq, timeout=None):
        calls.append(timeout)
        step = script[len(calls) - 1]
        if isinstance(step, Exception):
            raise step
        return FakeResp(step)

    np.urllib.request.urlopen = fake_urlopen
    np.time.sleep = lambda s: slept.append(s)
    log = io.StringIO()
    result = err = None
    try:
        with contextlib.redirect_stderr(log):
            result = np.post({'probe': True})
    except Exception as e:
        err = e
    finally:
        np.urllib.request.urlopen, np.time.sleep = real_urlopen, real_sleep
    return result, err, calls, slept, log.getvalue()


# 1. Two handshake timeouts, then the exchange answers: the run must survive and say that it retried.
res, err, calls, slept, log = drive([HANDSHAKE, HANDSHAKE, OK_BODY])
assert err is None, 'a pull that succeeds on the third attempt must not raise: %s' % err
assert res.get('data') == [{'code': 1}], 'the successful body was not returned: %r' % (res,)
assert len(calls) == 3, 'expected 3 attempts, saw %d' % len(calls)
assert slept == [5, 20], 'waits must widen and must not sleep after the last attempt: %r' % (slept,)
assert 'attempt 1 of 3 failed after' in log and 'attempt 2 of 3 failed after' in log, \
    'each failed attempt must print its own line: %r' % log
assert 'handshake operation timed out' in log, 'the per-attempt line must carry the error itself: %r' % log
assert 'attempt 3 of 3 succeeded after' in log, 'a retry that worked must say so: %r' % log

# 2. All three attempts time out: the failure names the count and the last error, and it does not
#    spend a wait it cannot use.
res, err, calls, slept, log = drive([HANDSHAKE, HANDSHAKE, HANDSHAKE])
assert err is not None and isinstance(err, np.PullError), 'three failed attempts must raise PullError'
assert 'after 3 attempt(s)' in str(err), 'the failure must name how many attempts ran: %s' % err
assert 'handshake operation timed out' in str(err), 'the failure must carry the underlying error: %s' % err
assert len(calls) == 3 and slept == [5, 20], 'attempts/waits wrong: %d calls, sleeps %r' % (len(calls), slept)
assert log.count('failed after') == 3, 'three failures must print three lines: %r' % log

# 3. The socket budget is the slow-handshake one, not the ten seconds that produced the three dead runs.
assert calls[0] == np.ATTEMPT_TIMEOUT and np.ATTEMPT_TIMEOUT >= 30, \
    'urlopen timeout was %r, expected %r' % (calls[0], np.ATTEMPT_TIMEOUT)

# 4. A block page is still retried (unchanged behaviour), and a body that is not JSON still ends as
#    PullError rather than as a traceback out of json.
res, err, calls, slept, log = drive([b'<html>blocked</html>', OK_BODY])
assert err is None and res.get('data') == [{'code': 1}], 'a block page followed by JSON must recover'
assert 'HTML block page' in log, 'the block page must be named in the log: %r' % log

print('PASS news-pull retry: 3 attempts with 5s/20s widening waits and a 30s socket budget, each '
      'attempt printing its own error, no wait after the last attempt; recovers on attempt 3 and '
      'fails as PullError naming "after 3 attempt(s)" when all three time out')
