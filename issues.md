# Issues

- [ ] The participant brief includes the hypothesis, which can name the fault. For a blind exercise the hypothesis has to be written without fault details; the kit does not check this.
- [ ] Placeholder detection looks for `TODO`, `FIXME`, `lorem` (any letter case), and `<`. A real sentence with `<` (for example "under <5%") is flagged and must be reworded. Other placeholder words such as `TBD` or `XXX` are not detected.
- [ ] The timeline in the run sheet is fixed: confirm at minute 0, inject at 2, remove at the duration, hot wash five minutes later. Because `duration_min` counts from minute 0, the fault runs for `duration_min - 2` minutes; the dependency timeout example says "for 15 minutes" with `duration_min: 15`, so its timeline gives the fault 13. Other timings need editing in the code.
- [ ] `max_customers` is a number the author writes; the kit does not check that it is a number or that it matches the scope.
- [ ] Only a single scenario is rendered at a time. A game day with several linked experiments needs separate files.
