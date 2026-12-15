# BUGWISE test log

## Automated checks
Run with `pytest -q` from the project root. The local suite covers the required edge cases plus input immutability and AI-failure propagation.

| # | Test input / scenario | Expected result | Result |
|---|---|---|---|
| 1 | Two identical titles in the same module | Candidate pair generated | PASS (automated) |
| 2 | Similar titles in different modules | Never generated as a candidate | PASS (automated) |
| 3 | Identical titles, different reproduction steps | Candidate passed to semantic AI review, not auto-merged | PASS (automated) |
| 4 | Bug with no reproduction steps | Accepted; blank steps retained | PASS (automated) |
| 5 | Empty CSV/dataframe | Clear validation error | PASS (automated) |
| 6 | Missing required columns | Clear validation error | PASS (automated) |
| 7 | Invalid reporter severity | Clear validation error | PASS (automated) |
| 8 | Dataset with no confirmed duplicate edges | No groups | PASS (automated) |
| 9 | Multiple duplicate groups | Separate module-local groups | PASS (automated) |
| 10 | Groq API failure / invalid JSON | Error propagated; not silently marked non-duplicate | PASS (automated) |

## Responsible AI and manual review
- The project includes synthetic examples and no personal or confidential data.
- Reporter severity remains in its own column; AI severity is stored separately.
- Cross-module comparisons are prevented in Python before candidate verification and checked again when building groups.
- The 10 automated cases above are not a substitute for the assignment's required **manual verification of at least 10 AI duplicate decisions**. Record actual pair IDs, model output, human verdict and notes here after configuring a real Groq key and running the sample data. No live API/manual review was performed during package generation.

## One prompt improvement and retest
The duplicate prompt was strengthened to distinguish same-module wording similarity from the same underlying defect, explicitly compare reproduction steps/failure behavior, and return `false` when evidence is insufficient. The offline test suite was rerun after this prompt edit and the same-module, cross-module, and different-steps checks passed. This demonstrates that the code-level safety tests pass; it does **not** establish improved real-world model precision. Compare at least 10 Groq decisions before and after the prompt change and enter the measured results here.

## Execution note
The package build verifies Python syntax and runs the offline tests. A live Groq integration test requires a valid `GROQ_API_KEY` and network access and is intentionally not represented as completed.
