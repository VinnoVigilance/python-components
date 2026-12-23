import sys
from pathlib import Path
from time import perf_counter


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))


from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from pipelines.watchlistPipeline import run_watchlist_pipeline


def main() -> None:
    dataset_codes = list(WATCHLIST_CONFIGS.keys())

    print("Watchlists to run:")
    print(dataset_codes)
    print(f"Total: {len(dataset_codes)}")

    for dataset_code in dataset_codes:
        print(f"\nStarting: {dataset_code}")

        started_at = perf_counter()

        try:
            run_watchlist_pipeline(
                dataset_code=dataset_code
            )

            elapsed = perf_counter() - started_at

            print(
                f"{dataset_code} finished "
                f"in {elapsed:.2f} seconds"
            )

        except Exception as exc:
            elapsed = perf_counter() - started_at

            print(
                f"{dataset_code} failed "
                f"after {elapsed:.2f} seconds: {exc}"
            )


if __name__ == "__main__":
    main()