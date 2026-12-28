"""The codes whose index rows carry a full analysis page - and therefore the rows the refresh patches.

This is a fact about the site, published already by the tag those rows show, not a statement about anyone's
holdings. It is the single list the daily refresh uses: which codes to ask the scanner for when the whole-market
scan is gated, which rows are patched when only they can be refreshed, and which rows link to the full page.

It is deliberately a plain file rather than a credential. A build that needs a secret only the owner can create
stops refreshing his own prices the first night he does not get round to it, and silent staleness is worse than
the shape we are avoiding. Keep the file alphabetical: an ordered run of codes is a fingerprint even when every
label is honest.
"""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parent / 'full_pages.json'


def codes():
    try:
        d = json.loads(PATH.read_text(encoding='utf-8'))
        return [str(c).strip().upper() for c in ((d.get('codes') if isinstance(d, dict) else d) or []) if str(c).strip()]
    except Exception as e:
        print('WARNING: full_pages.json unreadable (%s): no row links to a full page this run, and nothing is refreshed' % type(e).__name__)
        return []
