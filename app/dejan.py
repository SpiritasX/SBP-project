from app.benchmark import timed_query


@timed_query("Count joined actual load and price rows")
def actual_load_price_count(db, limit=None):
    pipeline = []

    if limit is not None:
        pipeline.append({"$limit": limit})

    pipeline.extend([
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "load_zone": "$zone",
                    "load_timestamp": "$timestamp",
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$zone", "$$load_zone"]},
                                    {"$eq": ["$timestamp", "$$load_timestamp"]},
                                ]
                            }
                        }
                    }
                ],
                "as": "price_data",
            }
        },
        {
            "$unwind": "$price_data"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "actual_load_mw": 1,
                "price_eur_mwh": "$price_data.price_eur_mwh",
                "load_cost_eur": {
                    "$multiply": [
                        "$actual_load_mw",
                        "$price_data.price_eur_mwh",
                    ]
                },
            }
        },
        {
            "$count": "total"
        }
    ])

    result = list(
        db.actual_load.aggregate(
            pipeline,
        )
    )

    if result:
        return result[0]["total"]

    return 0
