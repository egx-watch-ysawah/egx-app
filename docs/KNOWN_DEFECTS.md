# Known defects

Written by the publisher, newest first. One entry per defect that is real, reproducible and not yet fixed, with the date it was found and the thing that proves it. An entry leaves this file when it is fixed, and the commit that fixes it says which entry it closes.

## 2026-12-10 — Two renderers, one template grammar, and the reader sees the one that was behind

`scripts/card_templates.py` writes the card text at build time. `multiples.ts` re-renders the same templates in the browser at draw time. They do not agree, and the one a reader sees is the one that was behind.

Two disagreements, both found today by rendering all 169 templated cards through both renderers and comparing:

1. Slot precision. `{low:2}` and `{high:2}` print differently: the build keeps the value's own precision and pads to the slot (`13.30`, `0.5441`), the app prints exactly the slot's decimals and drops the trailing zero (`13.3`, `0.54`). On a card whose bound is `0.5441` that is a different number in the last digits, on a card nobody is looking at.
2. The `notnear=` condition. The build understands it; the app does not, and fails closed (`multiples.ts` line 166: unknown tokens are `bad_template`). Four cards use it (ARCC, AREH, FWRY, JUFO), so at any price inside their range the app cannot render them at all and leaves the stored sentence standing. They read correctly today only because the build wrote them today; tomorrow their sentence stops following the price.

Proof, 2026-12-10, every templated card with a price, both renderers, the card's own price as the input: 114 render identically; 13 differ only in slot precision; 37 show the app's review/hold placeholder where the build wrote a price sentence (a separate gate, not a formatting fault); 1 (UTOP) takes a different branch.

Order of work: precision first, then the token, both before a close. After both, the invariant is one sentence: the app renders what the build wrote, character for character.

## 2026-12-10 — Editing a file too large to replace whole

A script file passed to the browser is capped at 262,144 bytes, so a whole-file replace cannot carry a file like `fairvalue/card_templates.json` (436,325 bytes). Do not try: the edit silently never runs and the hour is gone.

Do this instead. Open the editor page, read the buffer with `view.state.doc.toString()`, find the row by its key, bound the window at the next row key, check each string you intend to change appears exactly once inside that window, dispatch only those ranges, then hash the **whole buffer** and compare it with the sha256 of the locally edited file. Submit only on an exact match. Proof: GBCO's row, 2026-12-10, whole-buffer sha256 `6e27364c7780f62ee1f32fe0c6a1c8599e83d6de58d014ccfcd21709e358e622` matched the local file before the commit went in.
