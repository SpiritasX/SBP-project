from app.db import get_client, get_db
from app import dejan_optimizations
from app import dejan_runs
from app.optimized import query1_optimized
from app.unoptimized import query1

def main():
    client = get_client()
    db = get_db(client)

    print("Connected database:", db.name)
    print("Collections:", db.list_collection_names())

    print("actual_load count:", db.actual_load.count_documents({}))
    print("prices count:", db.prices.count_documents({}))

    dejan_runs.run_query1(query1, db)

    dejan_optimizations.prepare(db)

    dejan_runs.run_query1(query1_optimized, db)

    client.close()


if __name__ == "__main__":
    main()