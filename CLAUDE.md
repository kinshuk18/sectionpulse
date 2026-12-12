# SectionPulse: working rules

Full brief: read SPEC.md first (local only, gitignored). Phases and acceptance tests come from the prompt, not from memory.

## Layout
- etl/ PySpark ETL; ml/ models and bottlenecks; db/ Oracle schema and PL/SQL
- api/ Spring Boot; web/ Angular; infra/ compose, monitoring; scripts/ helpers
- data/raw/ local dataset only, never committed

## Honesty rules (strict)
- Data is scraped third-party public data, not official CRIS/NTES/RTIS. README and UI must say so.
- No claims about causes of delay: the data has no cause field.
- Every number in README or resume comes from a script in this repo.
- No synthetic data in results. Never commit raw data, secrets or model files.
- Verify dataset columns, units and library versions before relying on them. Do not guess.
- Report failures and skipped steps plainly, with output.

## Fish shell rules
- No heredocs. Write files with the editor tools, not shell redirection tricks.
- Loops end with "; end". Quote every path.
- Use `set -x VAR value`, not `VAR=value cmd` chains with export.

## Process
- No sudo and no system package installs: print the commands for the user instead.
- Prefer Python venv in .venv (gitignored).
- Each phase ends with: acceptance tests, STATUS.md (under 30 lines), NOTES.md append, commit, short report.
- If the same bug survives two attempts, stop and say so.
