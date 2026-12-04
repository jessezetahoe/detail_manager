# Release history

Version numbers: the last digit for fixes, the middle digit for new features. The version
shows at the top left of the program and in Diagnostics. Each publish to the daily copy
gets a new number and an entry here; the git tag (vX.Y.Z) is set once it is verified.

## 0.5.0 (2026-12-04)
- Sort "Newest job first" (next to the result count, with Non-Library Details): biggest job number
  first; a detail in several jobs counts by its newest; in Both, library details by the newest job
  that used them, unused ones last.
- A detail found in several jobs now shows (and opens) its newest job's copy on the card, instead of
  whichever copy matched the search best (often the oldest). With one job chosen, that job's copy.
- Includes the 0.4.1 drive drop-out protection below (never published on its own).

## 0.4.1 (2026-12-02, not published separately)
- Drive drop-out protection during a refresh: a folder that cannot be read keeps its masters;
  more than 5 masters (and over 10% of a folder) gone at once are kept and listed in a yellow box
  with a "Remove them from Detail Manager" button (refreshes again first); a drive that drops out
  part-way stops the refresh cleanly, keeping earlier data. Masters from a folder that is no longer
  set (folder changed) are still removed as before.

## 0.4.0 (2026-12-02)
- Typo tolerance: a word that finds nothing as typed is matched to the nearest words in the index
  (3-5 letters: 1 letter off; 6+: 2; a swapped pair counts once; first letter must be right;
  1-2 letter codes and words with numbers stay exact). The result line says what was searched.
  Unfinished words too ("hydor" -> hydronics): compared with the start of index words,
  1 letter off from 4 letters, 2 from 9; the closer match wins, whole words on a tie.
- Results load as you scroll (80 at a time) instead of stopping at 80.

## 0.3.1 (2026-11-22)
- Floor system shows just Hydronics (once = hydronic, twice = not hydronic); the Traditional
  chip is gone. TRAD in a file name still wins over a "Hyd" scene name.

## 0.3.0 (2026-11-22)
- Filters (chips) under the search box: Joist, Floor system, Beam, Joist at beam, Location,
  Wall (Wall above / Wall below, read from the phrases Wall Abv / Wall Blw / Wall Abv Blw), Joist direction, Foundation, Other.
  Click once = must have, twice = must NOT have. Codes can be several words ("NW ABV").
  Floor system, Joist at beam, Location and Joist direction take one choice at a time
  (marked "one"); "must NOT have" chips still combine.
  Live counts per chip; set from master file names and scene names only (never notes);
  editable in chips.json.
- The result count says "80 of 1,234" when there are more matches than shown.

## 0.2.1 (2026-11-22)
- Fix: a LayOut file containing characters XML does not allow (e.g. an invisible control
  character inside a SketchUp tag name, found in job 1827 S0.3) is now read instead of being
  rejected. Staging files keep those characters byte-for-byte. Diagnostics/log notes such files.
- Version number shown at the top left and in Diagnostics.

## 0.2.0 (2026-11-22) - everything since Prototype 0.1
- Regression test suite on real masters; diagnostics log and Diagnostics panel
- Real titles (text beside N.T.S.) with the scene as a second line; clean notes (raw text kept)
- Category sidebar (from the scrapbook number); abbreviation fixes (hydronics, 2PLY/3PLY)
- Non-Library Details (job files): Library / Non-Library / Both, job list, exact-duplicate
  tally ("In N jobs"), most-used sort, library copies hidden in Both; backups and off-sheet
  details left out
- Detail cart (several details to LayOut at once, one staging file each)
- How To page (How To button)
- Render only new or changed masters; render from the toolkit menu with a progress window;
  Open in SketchUp at the detail's scene (needs the Zachary Engineering Toolkit)

## Prototype 0.1 (handoff from ChatGPT)
- Stable POC07A code path: index, search, full thumbnails, Open Detail staging
