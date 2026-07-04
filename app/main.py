from pprint import pprint

from app.db import get_client, get_db

from app.optimized.dusan import high_renewable_net_exports
from app.optimized.dusan import high_residual_load_net_imports
from app.optimized.dusan import low_prices_during_renewable_exports
from app.optimized.dusan import flows_from_cheaper_to_expensive_zones
from app.optimized.dusan import high_forecast_load_error_net_imports


def print_query_result(title, result):
    print()
    print("=" * 80)
    print(title)
    print("=" * 80)
    pprint(result)


def main():
    client = get_client()

    try:
        db = get_db(client)

        print("Connected database:", db.name)
        print("Collections:", db.list_collection_names())

        print()
        print("Collection counts:")
        print("actual_load:", db.actual_load.count_documents({}))
        print("prices:", db.prices.count_documents({}))
        print("zone_hourly_metrics:", db.zone_hourly_metrics.count_documents({}))
        print("flow_hourly_enriched:", db.flow_hourly_enriched.count_documents({}))

        queries = [
            (
                "1. High renewable hours and net exports by zone",
                high_renewable_net_exports,
            ),
            (
                "2. High residual load hours and net imports by zone",
                high_residual_load_net_imports,
            ),
            (
                "3. Negative or very low prices during renewable-rich net-export hours",
                low_prices_during_renewable_exports,
            ),
            (
                "4. Flows from cheaper to more expensive zones",
                flows_from_cheaper_to_expensive_zones,
            ),
            (
                "5. High forecast load error and net imports by zone",
                high_forecast_load_error_net_imports,
            ),
        ]

        for title, query_function in queries:
            result = query_function(db)
            print_query_result(title, result)

    finally:
        client.close()


if __name__ == "__main__":
    main()