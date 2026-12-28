#!/usr/bin/env python3
"""tv_symbol_alias.py: the feed symbol for a code when the code is not the symbol the feed carries.

A lookup, not a merge. One entry per code in tv_symbol_alias.json, each carrying the date it was verified and the
evidence for it; a code with no entry is its own symbol, which is every code but the ones listed. Nothing here
guesses: a wrong entry reads a different company's bars and would reconcile silently, so the entry says where the
mapping came from and the caller prints when it fires.

AIH (verified 28 December 2026): the close-build fetch asked the feed for EGX:AIH, the feed answered symbol error,
and one unresolvable symbol failed the whole feed step and exited 1 - the 28 December close was lost to a rename.
The exchange files the code's disclosures under AIHC.
"""
import json, os
_DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tv_symbol_alias.json')
def load(path=_DEFAULT):
    with open(path, encoding='utf8') as fh:
        return (json.load(fh) or {}).get('aliases') or {}
def symbol_for(code, aliases=None):
    """(symbol, entry). symbol is the code itself when no alias is recorded; entry is None then."""
    a = (aliases if aliases is not None else load()).get(code)
    if a and a.get('symbol'):
        return a['symbol'], a
    return code, None
