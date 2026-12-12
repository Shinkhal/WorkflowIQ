# Local dataset layout

| Path | Contents |
|---|---|
| `data/raw/BPI Challenge 2017.xes.gz` | Original event log. An extracted `.xes` copy can also serve as the ingestion input. |
| `data/raw/DATA.xml` | Dataset metadata, including the expected trace and event counts. |
| `data/interim/` | Optional intermediate data used during validation. |
| `data/processed/events.parquet` | Validated event table produced by the P0 ingestion task. |

The raw inputs and generated data are excluded by the repository's Git ignore rules. Use the team's staged dataset or the source linked in the [dataset notes](../docs/DATASET.md). See [team assignments](../docs/TEAM_TASKS.md) for the ingestion deliverable.

See the [BPI 2017 ingestion guide](../docs/BPI2017_INGESTION.md) for the run command, event columns, and validation results.
