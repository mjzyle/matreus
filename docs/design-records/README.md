# Design records

One record per phase of the desktop app, written when the phase ends. Each is a
single HTML page: an architecture diagram, the key flows, every core component
and how it interacts with the others, where data lives, the decisions made and
what they cost, and what isn't built yet. Read together, they show how the
design changed from phase to phase.

| Phase | Record | Code it describes |
| --- | --- | --- |
| 0: Foundations | [phase-0/design-record.html](phase-0/design-record.html) | PR 1, commit `8b39222` |

Open a record in a browser (on GitHub, download it or use a raw-HTML viewer).

## Making the next record

1. Copy the previous phase's folder, e.g. `phase-0/` to `phase-1/`.
2. Update `diagram.py` (the SVG, drawn by hand on a grid) and the content
   lists in `build.py` (components, flows, data locations, decisions, limits).
3. Run `python docs/design-records/phase-1/build.py`. It writes
   `design-record.html` next to the script.
4. Add a row to the table above.

Keep the sections in the same order, so records can be compared side by side:

1. **Header.** Phase, date, PR and commit, previous record.
2. **Summary.** What the phase added. From Phase 1 on, also what changed since the last record.
3. **Terms.** *DM-only content* (and *spoiler leaks*) versus *credentials*, as defined in [`docs/glossary.md`](../glossary.md).
4. **Architecture.** One diagram of the whole system, marking new and changed parts.
5. **Key flows.** Step by step, for what the app does.
6. **Components.** By layer: what it does, what it talks to, one note.
7. **Where data lives.** Locations and who can see them.
8. **Decisions.** The choice and what it cost.
9. **Known limits.** What isn't built or wired in yet.

Write records from the code, not from plans. If the code and a record
disagree, the code wins. Like everything in this repo, records are public:
no local paths, account details or credentials, and no DM-only content.
