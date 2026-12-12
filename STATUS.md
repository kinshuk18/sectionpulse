# STATUS (Phase 0)

## Done
- Machine check: Ubuntu 24.04, 12 cores, 15 GiB RAM, Docker 29.6.2 + Compose v5.3.1 running.
- Java 21.0.13, Python 3.12.3, git 2.43.0 present.
- Scaffold: etl/ ml/ db/ api/ web/ infra/ scripts/, README.md, CLAUDE.md, .gitignore.
- Dataset files already in data/raw/ (gitignored).
- gvenzl/oracle-free:slim pull started in background.

## Broken / blockers
- gh CLI not installed: GitHub repo not created, nothing pushed.
- Node 18.19.1 is too old for Angular 22 (needs ^22.22.3, ^24.15 or ^26).
- No Maven or Gradle on PATH (use the Spring Boot wrapper or install).
- Memory is tight: ~3.4 GiB available, 4.4 GiB swap in use; 8 other containers running.
- Disk: 27 GB free of 390 GB (93% used).

## Next
- Install gh, run `gh auth login`, create the repo and push.
- Install Node 22+ (nvm, no sudo) before Phase 5.
- Phase 1: verify dataset columns and units, then PySpark ETL.
