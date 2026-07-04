# app/optimized/plot_runtime_comparison.py

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


REPORTS_DIR = Path("data/reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

RUNTIME_CSV_PATH = REPORTS_DIR / "query_runtime_comparison.csv"
RUNTIME_PLOT_PATH = REPORTS_DIR / "query_runtime_comparison.png"
RUNTIME_LOG_PLOT_PATH = REPORTS_DIR / "query_runtime_comparison_log_scale.png"


def create_runtime_csv():
    rows = [
        {
            "query_number": 1,
            "query_name": "High renewable hours and net exports",
            "unoptimized_runtime_seconds": 103.7834,
            "optimized_runtime_seconds": 0.1234,
        },
        {
            "query_number": 2,
            "query_name": "High residual load hours and net imports",
            "unoptimized_runtime_seconds": (5329.6997 + 4696.9746) / 2,
            "optimized_runtime_seconds": 0.1225,
        },
        {
            "query_number": 3,
            "query_name": "Low prices during renewable-rich net-export hours",
            "unoptimized_runtime_seconds": 5085.1858,
            "optimized_runtime_seconds": 0.1496,
        },
        {
            "query_number": 4,
            "query_name": "Flows from cheaper to more expensive zones",
            "unoptimized_runtime_seconds": 13063.9441,
            "optimized_runtime_seconds": 0.0723,
        },
        {
            "query_number": 5,
            "query_name": "High forecast load error and net imports",
            "unoptimized_runtime_seconds": 5965.9331,
            "optimized_runtime_seconds": 0.0915,
        },
    ]

    df = pd.DataFrame(rows)

    df["speedup_factor"] = (
        df["unoptimized_runtime_seconds"] / df["optimized_runtime_seconds"]
    ).round(2)

    df.to_csv(RUNTIME_CSV_PATH, index=False)

    return df


def plot_runtime_comparison(df, log_scale=False):
    x = range(len(df))
    bar_width = 0.35

    fig, ax = plt.subplots(figsize=(12, 7))

    unoptimized_positions = [position - bar_width / 2 for position in x]
    optimized_positions = [position + bar_width / 2 for position in x]

    ax.bar(
        unoptimized_positions,
        df["unoptimized_runtime_seconds"],
        width=bar_width,
        label="Unoptimized",
    )

    ax.bar(
        optimized_positions,
        df["optimized_runtime_seconds"],
        width=bar_width,
        label="Optimized",
    )

    ax.set_title("Unoptimized vs Optimized Query Runtime")
    ax.set_xlabel("Query")
    ax.set_ylabel("Runtime (seconds)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(
        [f"Q{number}" for number in df["query_number"]],
    )
    ax.legend()

    if log_scale:
        ax.set_yscale("log")
        ax.set_title("Unoptimized vs Optimized Query Runtime (Log Scale)")
        output_path = RUNTIME_LOG_PLOT_PATH
    else:
        output_path = RUNTIME_PLOT_PATH

    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    plt.close(fig)

    print(f"Saved plot to: {output_path}")


def main():
    df = create_runtime_csv()

    print("Runtime comparison data:")
    print(df)

    plot_runtime_comparison(df, log_scale=False)
    plot_runtime_comparison(df, log_scale=True)

    print(f"Saved CSV to: {RUNTIME_CSV_PATH}")


if __name__ == "__main__":
    main()