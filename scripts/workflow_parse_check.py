#!/usr/bin/env python3
"""workflow_parse_check.py: every file in .github/workflows parses, and declares at least one job.

WHY THIS EXISTS (1 January 2027). Patch 12 and patch 13 added the same step to card-tests.yml and analysis-only.yml
with a colon inside an unquoted step name:

    - name: Build the tree the gate's suites read (offline: no fetch, no commit, no deploy)

An unquoted YAML scalar cannot hold a colon followed by a space, so both files stopped parsing. GitHub does not
report that as an invalid file: it creates a run for the push, starts NO job, and the run's conclusion reads as a
failure - indistinguishable, from the outside, from a failing test. card-tests was red on every push for two hours
while nothing ran at all. A WORKFLOW THAT DOES NOT PARSE IS NOT A FAILING TEST, IT IS A TEST THAT NEVER RAN, and the
two must not look alike in a conclusion.

WHAT IT CHECKS. Each file in .github/workflows must parse, and must declare at least one job. It stops at the first
file that fails and prints the file and the line, because a list of nine broken files is read as one.

HOW IT PARSES. With PyYAML when the interpreter has it; otherwise with a stdlib scan for the one class that cannot be
mistaken (a plain scalar holding ": "), and it says which engine ran. A missing module therefore cannot turn this
into a silent pass: the check always runs, and always names what it did.

USAGE
    python3 scripts/workflow_parse_check.py [DIRECTORY]        # default: <repo>/.github/workflows
    exit 0 all files parse and declare a job; 1 the first failure, named; 2 no workflow file was found at all
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A plain (unquoted) scalar cannot contain ": ". This is the shape that killed two workflows, and the shape a person
# writes by hand: a name, a description or an echo with a colon in it. Quoted values are exempt, and so is a line
# whose first colon is the key separator (that colon is followed by a space too, so the value is what gets scanned).
KEY_LINE = re.compile(r'^(?P<indent>\s*)(?:-\s+)?(?P<key>[A-Za-z0-9_.\-/]+):\s+(?P<value>.*)$')


def _strip_comment(value):
    """Drop a trailing # comment that is not inside quotes."""
    quote = None
    for i, ch in enumerate(value):
        if quote:
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
        elif ch == '#' and (i == 0 or value[i - 1] in ' \t'):
            return value[:i].rstrip()
    return value


def _plain_colon_scan(text):
    """Return (line_number, message) for the first unquoted scalar that holds ": ", or None."""
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = KEY_LINE.match(line)
        if not m:
            continue
        value = _strip_comment(m.group('value'))
        if not value or value[0] in ('"', "'", '|', '>', '[', '{', '&', '*'):
            continue
        if ': ' in value or value.endswith(':'):
            return n, ('an unquoted scalar holds a colon ("%s"): YAML reads the colon as a second key, and the file '
                       'does not parse' % value[:90])
    return None


def _has_job_fallback(text):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.rstrip() == 'jobs:':
            for nxt in lines[i + 1:]:
                if not nxt.strip() or nxt.lstrip().startswith('#'):
                    continue
                return bool(re.match(r'^\s{2,}[A-Za-z0-9_.\-]+\s*:', nxt))
    return False


def _step_conflicts(doc):
    """A step is either `uses:` or `run:`. Both, or `run:` with a `with:` block, is schema-invalid: GitHub refuses
    the whole workflow and starts no job. This is the second way a file can parse and still never run (1 Jan 2027)."""
    jobs = (doc or {}).get('jobs') if isinstance(doc, dict) else None
    if not isinstance(jobs, dict):
        return
    for job_name, job in jobs.items():
        steps = (job or {}).get('steps') if isinstance(job, dict) else None
        if not isinstance(steps, list):
            continue
        for i, step in enumerate(steps, 1):
            if not isinstance(step, dict):
                continue
            if 'run' in step and 'with' in step:
                yield job_name, i, ('step %d declares both run: and with:; a step is one or the other, and GitHub '
                                    'refuses the whole file' % i)
            if 'run' in step and 'uses' in step:
                yield job_name, i, ('step %d declares both run: and uses:; GitHub refuses the whole file' % i)


def check(directory):
    """Yield (path, line, message) for each failure. Empty when every file is clean."""
    if not os.path.isdir(directory):
        yield directory, 0, 'is not a directory'
        return
    names = sorted(n for n in os.listdir(directory) if n.endswith(('.yml', '.yaml')))
    if not names:
        yield directory, 0, ('holds no workflow file: an empty directory is not a clean one, so this check did not '
                             'look at anything')
        return

    try:
        import yaml  # noqa: F401  (probed, not used directly here)
        engine = 'PyYAML'
    except ImportError:
        engine = 'stdlib scan (PyYAML is not installed here)'
    print('workflow_parse_check: %d file(s) in %s, parsed with %s' % (len(names), directory, engine))

    for name in names:
        path = os.path.join(directory, name)
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
        if engine == 'PyYAML':
            import yaml
            try:
                doc = yaml.safe_load(text)
            except yaml.YAMLError as exc:
                mark = getattr(exc, 'problem_mark', None)
                line = (mark.line + 1) if mark is not None else 0
                problem = getattr(exc, 'problem', None) or str(exc).split('\n')[0]
                yield path, line, 'does not parse: %s' % problem
                continue
            jobs = (doc or {}).get('jobs') if isinstance(doc, dict) else None
            if not jobs:
                yield path, 0, 'declares no job, so GitHub would start nothing even if the file parsed'
                continue
            conflict = next(_step_conflicts(doc), None)
            if conflict:
                yield path, 0, 'job %s: %s' % (conflict[0], conflict[2])
                continue
        else:
            hit = _plain_colon_scan(text)
            if hit:
                yield path, hit[0], hit[1]
                continue
            if not _has_job_fallback(text):
                yield path, 0, 'declares no job, so GitHub would start nothing even if the file parsed'
                continue
        print('  ok %s' % name)


def main(argv):
    directory = argv[1] if len(argv) > 1 else os.path.join(ROOT, '.github', 'workflows')
    failures = list(check(directory))
    if not failures:
        return 0
    for path, line, message in failures[:1]:
        where = '%s:%d' % (path, line) if line else path
        print('FAIL %s %s' % (where, message))
    print('FAIL a workflow that does not parse is not a failing test, it is a test that never ran')
    return 1 if os.path.isdir(directory) and any(
        n.endswith(('.yml', '.yaml')) for n in (os.listdir(directory) if os.path.isdir(directory) else [])) else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
