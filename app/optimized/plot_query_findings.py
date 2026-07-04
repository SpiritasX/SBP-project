# app/optimized/plot_query_findings.py

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from app.db import get_client, get_db

from app.optimized.dusan import high_renewable_net_exports
from app.optimized.dusan import high_residual_load_net_imports
from app.optimized.dusan import low_prices_during_renewable_exports
from app.optimized.dusan import flows_from_cheaper_to_expensive_zones
from app.optimized.dusan import high_forecast_load_error_net_imports


REPORTS_DIR = Path("data/reports/query_findings")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def save_dataframe(df, filename):
    path = REPORTS_DIR / filename
    df.to_csv(path, index=False)
    print(f"Saved CSV: {path}")


def save_plot(filename):
    path = REPORTS_DIR / filename
    plt.tight_layout()
    plt.savefig(path, dpi=300)
    plt.close()
    print(f"Saved plot: {path}")


def plot_grouped_bar(
    df,
    index_column,
    category_column,
    value_column,
    title,
    ylabel,
    filename,
    true_label,
    false_label,
):
    pivot = df.pivot(
        index=index_column,
        columns=category_column,
        values=value_column,
    )

    pivot = pivot.rename(
        columns={
            True: true_label,
            False: false_label,
            1: true_label,
            0: false_label,
        }
    )

    pivot = pivot[[true_label, false_label]]

    ax = pivot.plot(kind="bar", figsize=(10, 6))

    ax.set_title(title)
    ax.set_xlabel("Zone")
    ax.set_ylabel(ylabel)
    ax.axhline(0, linewidth=1)
    ax.legend(title="Condition")
    ax.grid(axis="y", alpha=0.3)

    save_plot(filename)


def plot_high_renewable_net_exports(df):
    plot_grouped_bar(
        df=df,
        index_column="zone",
        category_column="high_renewable",
        value_column="average_net_export",
        title="Average net exports during high vs normal renewable hours",
        ylabel="Average net export (MW)",
        filename="q1_average_net_exports_high_renewable.png",
        true_label="High renewable hours",
        false_label="Normal renewable hours",
    )


def plot_high_residual_load_net_imports(df):
    plot_grouped_bar(
        df=df,
        index_column="zone",
        category_column="high_residual_load",
        value_column="average_net_import",
        title="Average net imports during high vs normal residual-load hours",
        ylabel="Average net import (MW)",
        filename="q2_average_net_imports_high_residual_load.png",
        true_label="High residual-load hours",
        false_label="Normal residual-load hours",
    )


def plot_very_low_price_probability(df):
    plot_df = df.copy()

    plot_df["condition"] = plot_df.apply(
        lambda row: (
            "High renewable + exporter"
            if row["high_renewable"] and row["net_exporter"]
            else "High renewable + importer"
            if row["high_renewable"] and not row["net_exporter"]
            else "Normal renewable + exporter"
            if not row["high_renewable"] and row["net_exporter"]
            else "Normal renewable + importer"
        ),
        axis=1,
    )

    pivot = plot_df.pivot(
        index="zone",
        columns="condition",
        values="probability_of_very_low_price",
    )

    pivot = pivot[
        [
            "High renewable + exporter",
            "High renewable + importer",
            "Normal renewable + exporter",
            "Normal renewable + importer",
        ]
    ]

    pivot = pivot * 100

    ax = pivot.plot(kind="bar", figsize=(12, 7))

    ax.set_title("Probability of very low prices by renewable and export status")
    ax.set_xlabel("Zone")
    ax.set_ylabel("Probability of very low price (%)")
    ax.legend(title="Condition")
    ax.grid(axis="y", alpha=0.3)

    save_plot("q3_very_low_price_probability.png")


def plot_cheap_to_expensive_flows(df):
    plot_df = df.copy()

    plot_df["flow_category"] = plot_df["cheap_to_expensive"].map(
        {
            True: "Cheaper to more expensive",
            False: "More expensive to cheaper",
        }
    )

    ax = plot_df.set_index("flow_category")["number_of_transfers"].plot(
        kind="pie",
        autopct="%1.1f%%",
        figsize=(8, 8),
    )

    ax.set_title("Cross-border flows by price direction")
    ax.set_ylabel("")

    save_plot("q4_flows_by_price_direction_pie.png")


def plot_forecast_error_net_imports(df):
    plot_grouped_bar(
        df=df,
        index_column="zone",
        category_column="high_forecast_load_error",
        value_column="average_net_imports_mw",
        title="Average net imports during high vs normal forecast-error hours",
        ylabel="Average net import (MW)",
        filename="q5_average_net_imports_high_forecast_error.png",
        true_label="High forecast-error hours",
        false_label="Normal forecast-error hours",
    )


def main():
    client = get_client()

    try:
        db = get_db(client)

        q1 = pd.DataFrame(high_renewable_net_exports(db))
        q2 = pd.DataFrame(high_residual_load_net_imports(db))
        q3 = pd.DataFrame(low_prices_during_renewable_exports(db))
        q4 = pd.DataFrame(flows_from_cheaper_to_expensive_zones(db))
        q5 = pd.DataFrame(high_forecast_load_error_net_imports(db))

        save_dataframe(q1, "q1_high_renewable_net_exports.csv")
        save_dataframe(q2, "q2_high_residual_load_net_imports.csv")
        save_dataframe(q3, "q3_low_prices_during_renewable_exports.csv")
        save_dataframe(q4, "q4_flows_from_cheaper_to_expensive.csv")
        save_dataframe(q5, "q5_high_forecast_error_net_imports.csv")

        plot_high_renewable_net_exports(q1)
        plot_high_residual_load_net_imports(q2)
        plot_very_low_price_probability(q3)
        plot_cheap_to_expensive_flows(q4)
        plot_forecast_error_net_imports(q5)

    finally:
        client.close()


if __name__ == "__main__":
    main()