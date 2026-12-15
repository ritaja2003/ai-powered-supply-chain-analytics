# Data

| Folder | Contents |
|---|---|
| `raw/india/` | Original India CSVs (aggregate + order lines), never modified |
| `raw/usa/` | Original USA CSVs (aggregate + order lines), never modified |
| `processed/` | Cleaned outputs produced by the Python pipeline |

## Rules
- **Raw data is immutable.** Transformations write to `processed/`, never back to `raw/`.
- **CSV/Excel/Parquet files are git-ignored** by default. Whether to commit small sample files will be decided in Phase 2, after inspecting the data.
- File names and column descriptions will be documented in `docs/data_dictionary/` during Phase 2.
