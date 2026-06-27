from app.db import get_client, get_db
from app.dejan import actual_load_price_count


def main():
    client = get_client()
    db = get_db(client)

    print("Connected database:", db.name)
    print("Collections:", db.list_collection_names())

    print("actual_load count:", db.actual_load.count_documents({}))
    print("prices count:", db.prices.count_documents({}))

    db.actual_load.create_index([("zone", 1), ("timestamp", 1)], name="idx1")
    db.prices.create_index([("zone", 1), ("timestamp", 1)], name="idx2")

    total = actual_load_price_count(db, limit=1000)
    print("Count result:", total)

    client.close()


if __name__ == "__main__":
    main()