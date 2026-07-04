from datetime import datetime, timezone
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

zones = ["DE_LU", "DK_1", "ES", "FR"]

def run_query1(query, db):
    start_time = datetime(2025, 12, 1, 0, 0, tzinfo=timezone.utc)
    end_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    results = query(db, start_time, end_time)

    renewable_share_buckets = [
        "0% to 10%",
        "10% to 25%",
        "25% to 50%",
        "50% to 75%",
        "75% to 100%"
    ]

    df = pd.DataFrame(results)

    df["renewable_share_bucket"] = pd.Categorical(
        df["renewable_share_bucket"],
        categories=renewable_share_buckets,
        ordered=True
    )

    df = df.sort_values(["zone", "renewable_share_bucket"])

    print(df)

    price_pivot = df.pivot(
        index="renewable_share_bucket",
        columns="zone",
        values="avg_price_eur_mwh"
    ).reindex(renewable_share_buckets)

    ax = price_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Average Electricity Price by Renewable Generation Share")
    ax.set_xlabel("Renewable generation share")
    ax.set_ylabel("Average price (EUR/MWh)")
    ax.legend(title="Zone")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("renewable_share_to_average_price.png", dpi=300, bbox_inches="tight")
    plt.close()

    count_pivot = df.pivot(
        index="renewable_share_bucket",
        columns="zone",
        values="count"
    ).reindex(renewable_share_buckets)

    ax = count_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Number of Observations by Renewable Generation Share")
    ax.set_xlabel("Renewable generation share")
    ax.set_ylabel("Count")
    ax.legend(title="Zone")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("renewable_share_observation_count.png", dpi=300, bbox_inches="tight")
    plt.close()

    return df

def run_query2(query, db):
    start_time = datetime(2025, 12, 1, 0, 0, tzinfo=timezone.utc)
    end_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    results = query(db, start_time, end_time)

    df = pd.DataFrame(results)

    periods = [
        "Low renewable",
        "Normal/high renewable"
    ]

    df["renewable_period"] = pd.Categorical(
        df["renewable_period"],
        categories=periods,
        ordered=True
    )

    df = df.sort_values(["zone", "renewable_period"])

    print(df)

    spike_pivot = df.pivot(
        index="zone",
        columns="renewable_period",
        values="spike_rate_pct"
    ).reindex(columns=periods)

    ax = spike_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Price Spike Rate During Low Renewable Generation Periods")
    ax.set_xlabel("Zone")
    ax.set_ylabel("Spike rate (%)")
    ax.legend(title="Renewable period")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("low_renewable_price_spike_rate.png", dpi=300, bbox_inches="tight")
    plt.close()

    price_pivot = df.pivot(
        index="zone",
        columns="renewable_period",
        values="avg_price"
    ).reindex(columns=periods)

    ax = price_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Average Price During Low Renewable Generation Periods")
    ax.set_xlabel("Zone")
    ax.set_ylabel("Average price (EUR/MWh)")
    ax.legend(title="Renewable period")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("low_renewable_average_price.png", dpi=300, bbox_inches="tight")
    plt.close()

    count_pivot = df.pivot(
        index="zone",
        columns="renewable_period",
        values="count"
    ).reindex(columns=periods)

    ax = count_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Observation Count by Renewable Generation Period")
    ax.set_xlabel("Zone")
    ax.set_ylabel("Count")
    ax.legend(title="Renewable period")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("low_renewable_observation_count.png", dpi=300, bbox_inches="tight")
    plt.close()

def run_query3(query, db):
    start_time = datetime(2025, 12, 1, tzinfo=timezone.utc)
    end_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    results = query(
        db,
        start_time,
        end_time
    )

    df = pd.DataFrame(results)

    df["timestamp"] = pd.to_datetime(df["timestamp"])

    fig, axes = plt.subplots(
        nrows=2,
        ncols=2,
        figsize=(16, 10),
        sharex=True,
        sharey=True
    )

    axes = axes.flatten()

    for ax, zone in zip(axes, zones):
        group = df[df["zone"] == zone]

        ax.plot(
            group["timestamp"],
            group["current_price"],
            # marker="o",
            label=f"{start_time.year} price"
        )

        ax.plot(
            group["timestamp"],
            group["previous_price"],
            # marker="o",
            label=f"{start_time.year - 1} price"
        )

        ax.set_title(zone)
        ax.set_xlabel("Time")
        ax.set_ylabel("Price (EUR/MWh)")
        ax.legend()
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=3))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))

    fig.suptitle(f"{start_time.year} vs {start_time.year - 1} electricity prices by zone", fontsize=16)
    fig.autofmt_xdate(rotation=45)

    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(f"{start_time.year}_vs_{start_time.year - 1}_prices_by_zone.png", dpi=300, bbox_inches="tight")
    plt.close()

def run_query4(query, db):
    start_time = datetime(2025, 12, 1, 0, 0, tzinfo=timezone.utc)
    end_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    results = query(db, start_time, end_time)

    error_buckets = ["< 2%", "2% to 5%", "5% to 10%", "> 10%"]

    df = pd.DataFrame(results)

    df["error_bucket"] = pd.Categorical(
        df["error_bucket"],
        categories=error_buckets,
        ordered=True
    )

    df = df.sort_values(["zone", "error_bucket"])

    # Plot 1: spike rate by error bucket
    spike_pivot = df.pivot(
        index="error_bucket",
        columns="zone",
        values="spike_rate_pct"
    ).reindex(error_buckets)

    ax = spike_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Price Spike Rate by Load Forecast Error")
    ax.set_xlabel("Absolute load forecast error")
    ax.set_ylabel("Spike rate (%)")
    ax.legend(title="Zone")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("forecast_error_to_price_spike_rate.png", dpi=300, bbox_inches="tight")
    plt.close()

    # Plot 2: average price by error bucket
    price_pivot = df.pivot(
        index="error_bucket",
        columns="zone",
        values="avg_price"
    ).reindex(error_buckets)

    ax = price_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Average Price by Load Forecast Error")
    ax.set_xlabel("Absolute load forecast error")
    ax.set_ylabel("Average price (EUR/MWh)")
    ax.legend(title="Zone")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("forecast_error_to_average_price.png", dpi=300, bbox_inches="tight")
    plt.close()

    # Plot 3: observation count by bucket
    count_pivot = df.pivot(
        index="error_bucket",
        columns="zone",
        values="count"
    ).reindex(error_buckets)

    ax = count_pivot.plot(
        kind="bar",
        figsize=(10, 5)
    )

    ax.set_title("Number of Observations by Load Forecast Error")
    ax.set_xlabel("Absolute load forecast error")
    ax.set_ylabel("Count")
    ax.legend(title="Zone")
    ax.grid(axis="y", alpha=0.3)

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig("forecast_error_count.png", dpi=300, bbox_inches="tight")
    plt.close()

def run_query5(query, db):
    start_time = datetime(2025, 12, 1, 0, 0, tzinfo=timezone.utc)
    end_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    results = query(db, start_time, end_time)

    df = pd.DataFrame(results)

    for zone in zones:
        zone_df = df[df["zone"] == zone].copy()
        zone_df = zone_df.sort_values("timestamp")

        zone_df["price_z"] = (zone_df["price_eur_mwh"] - zone_df["price_eur_mwh"].mean()) / zone_df["price_eur_mwh"].std()
        zone_df["actual_load_z"] = (zone_df["actual_load_mw"] - zone_df["actual_load_mw"].mean()) / zone_df["actual_load_mw"].std()
        zone_df["residual_load_z"] = (zone_df["residual_load_mw"] - zone_df["residual_load_mw"].mean()) / zone_df["residual_load_mw"].std()

        actual_corr = zone_df["price_eur_mwh"].corr(zone_df["actual_load_mw"])
        residual_corr = zone_df["price_eur_mwh"].corr(zone_df["residual_load_mw"])

        fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)

        axes[0].plot(zone_df["timestamp"], zone_df["price_z"], label="Price")
        axes[0].plot(zone_df["timestamp"], zone_df["actual_load_z"], label="Actual load")

        axes[0].set_title(
            f"{zone}: Price vs Actual Load "
            f"(corr = {actual_corr:.3f})"
        )
        axes[0].set_ylabel("Z-score")
        axes[0].legend()
        axes[0].grid(alpha=0.3)

        axes[1].plot(zone_df["timestamp"], zone_df["price_z"], label="Price")
        axes[1].plot(zone_df["timestamp"], zone_df["residual_load_z"], label="Residual load")

        axes[1].set_title(
            f"{zone}: Price vs Residual Load "
            f"(corr = {residual_corr:.3f})"
        )
        axes[1].set_xlabel("Timestamp")
        axes[1].set_ylabel("Z-score")
        axes[1].legend()
        axes[1].grid(alpha=0.3)

        plt.tight_layout()
        plt.savefig(f"{zone}_price_vs_load.png", dpi=300, bbox_inches="tight")
        plt.close()