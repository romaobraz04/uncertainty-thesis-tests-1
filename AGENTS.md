\# Project: two-stage robust location-transportation, Benders vs C\&CG



Goal: reproducible baseline study comparing Benders decomposition and

column-and-constraint generation (C\&CG) on a two-stage robust

location-transportation problem with budgeted demand uncertainty.



Rules

\- Python 3.11+. Dependencies: numpy, pandas, matplotlib, pulp, highspy, pytest.

&#x20; Default solver: HiGHS via PuLP. Keep all solver calls in solvers.py so a

&#x20; different solver (e.g. Gurobi) can be swapped in later.

\- Layout: src/ (code), tests/, results/ (CSV, logs, figures), report/.

\- Never invent or hand-type numbers. Every number in the report must come from

&#x20; a CSV in results/. If something fails or is inconclusive, say so.

\- Fixed random seeds. Record solver name/version, machine info, and all

&#x20; tolerances in results/meta.json.

\- Long runs must append one CSV row per finished run and skip rows already

&#x20; done, so they can be resumed after a crash or timeout.

\- MIP tolerances: relative gap 1e-9, feasibility 1e-9. Never use a master

&#x20; bound from an unfinished (gap > 0) solve as a valid lower bound without

&#x20; using the solver's reported best bound.

\- Run pytest before finishing any task. Report which tests pass.

\- Small, readable code with docstrings. No premature optimization.



Additional rules for this project phase

\- Read docs/literature\_tracker.md first. Respect its depth codes: do not

&#x20; cite a paper beyond the depth listed. When you read a paper in full, add or

&#x20; upgrade its row (D2) and note the sections/equations you relied on. When you

&#x20; replicate it in code, mark D3.

\- Third-party code goes in vendor/<name>/ with its LICENSE file. Check the

&#x20; license before reuse. Never paste third-party code into src/ without saying so.

\- Never state a model detail "from memory". Every model equation in your notes

&#x20; must cite an equation or section number of the source paper.

\- If you have no internet access, stop and list exactly which files the user must

&#x20; upload (paper PDF, repository zip).

