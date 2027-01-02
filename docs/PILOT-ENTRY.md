# Joining the pilot means the drawer joins with it

The explanation arrow on the capital-returns card renders only for the codes in `PILOT_RECORDS` (`ui2026/Why.tsx`):
`Arrow` returns null for everything else, so a non-pilot card has no arrow, no drawer, and no reader for anything the
record wrote in `drawer_notes`.

Measured on 2 January 2027: 78 of the 183 records carry `drawer_notes`, and 3 codes are in the pilot, so **75 records
carry sentences that are written, checked by nobody and unread by anyone**. They are the same population as the 85
unrendered sentences on 33 bundle codes, one level down, and they are invisible in the opposite way: nothing is missing
from the screen, so no check that looks at the screen can find them.

## The rule

1. When a code joins `PILOT_RECORDS`, its drawer is part of what joins. Read the opened drawer on the served page as part
   of the joining, not after something goes wrong.
2. A drawer sentence that states a figure is a claim about the record's current value. When the record's value changes,
   the sentence changes in the same commit - the number in the prose is the number a reader would compare with the chip.
3. A record outside the pilot whose drawer is corrected is not thereby verified: the correction is right, and it stays
   unread until the code joins.

## The queue

- **ASPI** - first entry. Released from HELD on 2 January 2027 with its ROCE corrected three times that night (15.5 on a
  wrong base, 24.7 on the right base and the wrong convention, 32.1 on both right). Its `drawer_notes[0]` was corrected
  in the same patch to read 32.1 on the average base of 978.9 with the closing 1,271.6 and the opening 686.3 named, and
  it has not been read on a page because no arrow renders. When ASPI joins the pilot, read the opened drawer and report
  what it prints before anything else about the joining is called done.
