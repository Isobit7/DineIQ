# DineIQ — Troubleshooting Guide

Quick fixes for common local setup, startup, data, and UI issues.

| Problem | Likely Cause | Fix |
|---|---|---|
| **"No verified build run found"** | `artifacts/current_run.json` is missing | Run `python scripts/build_pipeline.py --input "data/raw/SkyCity Auckland Restaurants & Bars.csv" --policy policy.json --mode real --feature-variant no_geo_growth` |
| **Checksum mismatch error** | A file inside `artifacts/runs/<run_id>/` was modified manually | Run `python scripts/verify_data.py` to see which file changed; rebuild cleanly via `scripts/build_pipeline.py` |
| **`ModuleNotFoundError: No module named 'streamlit'`** | Wrong Python interpreter active | Activate `conda activate dineiq` or launch via `START.bat` |
| **Port 8501 already in use** | Another Streamlit server is running | `START.bat` auto-picks the next free port in `8501–8510`, or stop the old server with `Ctrl+C` |
| **`PolicyError: Unknown policy key` or weights not summing to 1.0** | Typo or unbalanced weights in `policy.json` | Fix `policy.json` (weights must be non-negative and sum to exactly `1.0`) and run `python -m pytest tests/unit/test_policy.py` |
| **Ambiguous percent/rate column error** | New input CSV has percentages like `32` instead of `0.32` | List the documented column names under `percent_columns` in `config/column_mapping.json` |
| **Food thumbnails missing** | Running from a corrupted asset directory | Verify WebP files exist under `assets/images/cuisines/` (`ui/components/cuisine_images.py` reads relative to repo root via `config/paths.py`) |
| **Changes to CSS do not appear** | `ui/theme/styles.py` caches compiled CSS in-process | Restart Streamlit (or press `C` → Clear cache in the app menu) after editing `assets/styles/*.css` |
| **Ruff reports import order or unused imports** | Minor style drift after editing | Run `python -m ruff check --fix .` and review any remaining warnings |
| **Architecture test fails** | Backend code imported `ui` or `streamlit` | Move display-only helpers to `ui/` or shared pure-Python constants to `config/constants.py` |

For detailed logs when debugging pipeline builds, check `logs/dineiq.log` (when file logging is enabled in `src/utils/logging.py`).
