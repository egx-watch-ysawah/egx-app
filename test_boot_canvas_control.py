#!/usr/bin/env python3
"""test_boot_canvas_control.py: the browser check passes on the built tree and goes red when #boot is left in the DOM.

A CHECK NOBODY PROVED CAN FAIL IS A NOTE (main, 1 January 2027). scripts/check_boot_and_canvas.mjs carries the two
runtime facts that test_v92_bootshell and test_v66_runtime could only pretend to assert. This proves the check itself,
on the built tree, twice: once as built (it must pass) and once with a shell left in the DOM (it must fail, and name it).

It needs a browser and a server, so it is not a card-gate suite: it runs where the browser checks run, next to
check_why_page.mjs, after the build.

Usage: python3 test_boot_canvas_control.py [--dist dist] [--code ABUK]
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__))


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve(directory, port):
    p = subprocess.Popen([sys.executable, '-m', 'http.server', str(port), '--directory', directory],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.2):
                return p
        except OSError:
            time.sleep(0.1)
    return p


def run_check(port, code):
    return subprocess.run(['node', os.path.join(ROOT, 'scripts', 'check_boot_and_canvas.mjs'), code,
                           '--base', 'http://127.0.0.1:%d' % port],
                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dist', default=os.path.join(ROOT, 'dist'))
    ap.add_argument('--code', default='ABUK')
    args = ap.parse_args()
    if not os.path.isdir(args.dist):
        print('FAIL no built tree at %s: run node build.mjs first (a check with nothing to read proves nothing)' % args.dist)
        return 1
    bad = 0
    work = tempfile.mkdtemp(prefix='bootcheck-')
    try:
        clean = os.path.join(work, 'clean')
        shutil.copytree(args.dist, clean)
        port = free_port()
        srv = serve(clean, port)
        try:
            ok = run_check(port, args.code)
        finally:
            srv.terminate()
        if ok.returncode == 0 and 'PAGE OK' in ok.stdout:
            print('PASS the built tree passes: %s' % ok.stdout.strip().splitlines()[-1][:140])
        else:
            bad += 1
            print('FAIL the built tree did not pass (exit %s): %s' % (ok.returncode, ok.stdout.strip()[-200:]))

        # The negative: the same tree with a shell left in the DOM, which is the fault the retired regex could not see.
        broken = os.path.join(work, 'broken')
        shutil.copytree(args.dist, broken)
        idx = os.path.join(broken, 'index.html')
        with open(idx, encoding='utf-8') as fh:
            html = fh.read()
        if '</body>' not in html:
            print('FAIL index.html has no </body> to inject before, so the negative case cannot be built')
            return 1
        with open(idx, 'w', encoding='utf-8') as fh:
            fh.write(html.replace('</body>', '<div id="boot">stale shell left behind</div></body>', 1))
        port = free_port()
        srv = serve(broken, port)
        try:
            neg = run_check(port, args.code)
        finally:
            srv.terminate()
        if neg.returncode == 1 and 'PAGE FAILED' in neg.stdout and '#boot' in neg.stdout:
            print('PASS a shell left in the DOM goes red: %s' % neg.stdout.strip().splitlines()[-1][:140])
        else:
            bad += 1
            print('FAIL a shell left in the DOM did not go red (exit %s): %s' % (neg.returncode, neg.stdout.strip()[-200:]))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('\n%d failure(s)' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
