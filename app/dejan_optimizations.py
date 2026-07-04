from pymongo import ASCENDING
from pymongo.errors import CollectionInvalid
from datetime import datetime, timezone

ZONES = ["DE_LU", "DK_1", "ES", "FR"]

PRICES = "prices"
ACTUAL_LOAD = "actual_load"
LOAD_FORECAST = "load_forecast"
GENERATION_BY_TYPE = "generation_by_type"

TMP_GENERATION_ZONE_HOUR = "_tmp_generation_zone_hour"
ZONE_HOURLY_METRICS = "zone_hourly_metrics"

RENEWABLE_TYPES = ["Wind Onshore", "Wind Offshore", "Solar"]

LOW_RENEWABLE_THRESHOLD = 25
PRICE_SPIKE_THRESHOLD = 120

start_time = datetime(2025, 12, 1, 0, 0, tzinfo=timezone.utc)
end_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

def create_collection_if_missing(db, name):
    try:
        db.create_collection(name)
    except CollectionInvalid:
        pass

def create_raw_indexes(db):
    print("Creating raw indexes...")

    db[PRICES].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_prices_zone_timestamp"
    )

    db[PRICES].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING)],
        name="idx_prices_timestamp_zone"
    )

    db[ACTUAL_LOAD].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_actual_load_zone_timestamp"
    )

    db[LOAD_FORECAST].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_load_forecast_zone_timestamp"
    )

    db[GENERATION_BY_TYPE].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING), ("psr_type", ASCENDING)],
        name="idx_generation_timestamp_zone_psr"
    )

    db[GENERATION_BY_TYPE].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING), ("psr_type", ASCENDING)],
        name="idx_generation_zone_timestamp_psr"
    )

def prepare_tmp_generation_zone_hour(db):
    print("Preparing temporary generation zone-hour collection...")

    db[TMP_GENERATION_ZONE_HOUR].drop()
    create_collection_if_missing(db, TMP_GENERATION_ZONE_HOUR)

    db[TMP_GENERATION_ZONE_HOUR].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_tmp_generation_zone_timestamp"
    )


def build_tmp_generation_zone_hour(db):
    print("Building temporary generation zone-hour collection...")

    pipeline = [
        {
            "$match": {
                "timestamp": {
                    "$gte": start_time,
                    "$lt": end_time
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp"
                },
                "renewable_generation_mw": {
                    "$sum": {
                        "$cond": [
                            { "$in": [ "$psr_type", RENEWABLE_TYPES ] },
                            "$generation_mw",
                            0
                        ]
                    }
                },
                "total_generation_mw": {
                    "$sum": "$generation_mw"
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "renewable_generation_mw": 1,
                "total_generation_mw": 1,
                "renewable_share_pct": {
                    "$cond": [
                        { "$eq": [ "$total_generation_mw", 0 ] },
                        None,
                        {
                            "$multiply": [
                                {
                                    "$divide": [
                                        "$renewable_generation_mw",
                                        "$total_generation_mw"
                                    ]
                                },
                                100
                            ]
                        }
                    ]
                }
            }
        },
        {
            "$merge": {
                "into": TMP_GENERATION_ZONE_HOUR,
                "on": ["zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert"
            }
        }
    ]

    list(db[GENERATION_BY_TYPE].aggregate(pipeline, allowDiskUse=True))

def prepare_zone_hourly_metrics(db):
    print("Preparing zone_hourly_metrics...")

    db[ZONE_HOURLY_METRICS].drop()
    create_collection_if_missing(db, ZONE_HOURLY_METRICS)

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_metrics_zone_timestamp"
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING)],
        name="idx_metrics_timestamp_zone"
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING), ("renewable_share_bucket", ASCENDING)],
        name="idx_metrics_timestamp_zone_renewable_bucket"
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING), ("renewable_period", ASCENDING)],
        name="idx_metrics_timestamp_zone_renewable_period"
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("timestamp", ASCENDING), ("zone", ASCENDING), ("forecast_error_bucket", ASCENDING)],
        name="idx_metrics_timestamp_zone_error_bucket"
    )

def build_zone_hourly_metrics(db):
    print("Building zone_hourly_metrics...")

    pipeline = [
        {
            "$match": {
                "timestamp": {
                    "$gte": start_time,
                    "$lt": end_time
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "price_eur_mwh": 1
            }
        },
        {
            "$lookup": {
                "from": ACTUAL_LOAD,
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", start_time ] },
                                    { "$lt": [ "$timestamp", end_time ] },
                                    { "$eq": [ "$zone", "$$current_zone" ] },
                                    { "$eq": [ "$timestamp", "$$current_timestamp" ] }
                                ]
                            }
                        }
                    },
                    {
                        "$project": {
                            "_id": 0,
                            "actual_load_mw": 1
                        }
                    }
                ],
                "as": "actual_load"
            }
        },
        {
            "$unwind": "$actual_load"
        },
        {
            "$lookup": {
                "from": LOAD_FORECAST,
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", start_time ] },
                                    { "$lt": [ "$timestamp", end_time ] },
                                    { "$eq": [ "$zone", "$$current_zone" ] },
                                    { "$eq": [ "$timestamp", "$$current_timestamp" ] }
                                ]
                            }
                        }
                    },
                    {
                        "$project": {
                            "_id": 0,
                            "forecast_load_mw": 1
                        }
                    }
                ],
                "as": "load_forecast"
            }
        },
        {
            "$unwind": "$load_forecast"
        },
        {
            "$lookup": {
                "from": TMP_GENERATION_ZONE_HOUR,
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", start_time ] },
                                    { "$lt": [ "$timestamp", end_time ] },
                                    { "$eq": [ "$zone", "$$current_zone" ] },
                                    { "$eq": [ "$timestamp", "$$current_timestamp" ] }
                                ]
                            }
                        }
                    }
                ],
                "as": "generation"
            }
        },
        {
            "$unwind": "$generation"
        },
        {
            "$set": {
                "actual_load_mw": "$actual_load.actual_load_mw",
                "forecast_load_mw": "$load_forecast.forecast_load_mw",
                "renewable_generation_mw": "$generation.renewable_generation_mw",
                "total_generation_mw": "$generation.total_generation_mw",
                "renewable_share_pct": "$generation.renewable_share_pct"
            }
        },
        {
            "$set": {
                "forecast_load_error_mw": {
                    "$subtract": [ "$actual_load_mw", "$forecast_load_mw" ]
                },
                "forecast_load_error_pct": {
                    "$cond": [
                        { "$ne": [ "$forecast_load_mw", 0 ] },
                        {
                            "$multiply": [
                                {
                                    "$divide": [
                                        {
                                            "$abs": {
                                                "$subtract": [
                                                    "$actual_load_mw",
                                                    "$forecast_load_mw"
                                                ]
                                            }
                                        },
                                        "$forecast_load_mw"
                                    ]
                                },
                                100
                            ]
                        },
                        None
                    ]
                },
                "residual_load_mw": {
                    "$subtract": [ "$actual_load_mw", "$renewable_generation_mw" ]
                },
                "price_spike": {
                    "$cond": [
                        { "$gt": [ "$price_eur_mwh", PRICE_SPIKE_THRESHOLD ] },
                        1,
                        0
                    ]
                }
            }
        },
        {
            "$set": {
                "renewable_share_bucket": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 10 ] },
                                "then": "0% to 10%"
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 25 ] },
                                "then": "10% to 25%"
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 50 ] },
                                "then": "25% to 50%"
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 75 ] },
                                "then": "50% to 75%"
                            }
                        ],
                        "default": "75% to 100%"
                    }
                },
                "renewable_bucket_order": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 10 ] },
                                "then": 0
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 25 ] },
                                "then": 1
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 50 ] },
                                "then": 2
                            },
                            {
                                "case": { "$lt": [ "$renewable_share_pct", 75 ] },
                                "then": 3
                            }
                        ],
                        "default": 4
                    }
                },
                "renewable_period": {
                    "$cond": [
                        { "$lt": [ "$renewable_share_pct", LOW_RENEWABLE_THRESHOLD ] },
                        "Low renewable",
                        "Normal/high renewable"
                    ]
                },
                "renewable_period_order": {
                    "$cond": [
                        { "$lt": [ "$renewable_share_pct", LOW_RENEWABLE_THRESHOLD ] },
                        0,
                        1
                    ]
                }
            }
        },
        {
            "$set": {
                "forecast_error_bucket": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 2 ] },
                                "then": "< 2%"
                            },
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 5 ] },
                                "then": "2% to 5%"
                            },
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 10 ] },
                                "then": "5% to 10%"
                            }
                        ],
                        "default": "> 10%"
                    }
                },
                "forecast_error_bucket_order": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 2 ] },
                                "then": 0
                            },
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 5 ] },
                                "then": 1
                            },
                            {
                                "case": { "$lt": [ "$forecast_load_error_pct", 10 ] },
                                "then": 2
                            }
                        ],
                        "default": 3
                    }
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "price_eur_mwh": 1,
                "actual_load_mw": 1,
                "forecast_load_mw": 1,
                "forecast_load_error_mw": 1,
                "forecast_load_error_pct": 1,
                "forecast_error_bucket": 1,
                "forecast_error_bucket_order": 1,
                "renewable_generation_mw": 1,
                "total_generation_mw": 1,
                "renewable_share_pct": 1,
                "renewable_share_bucket": 1,
                "renewable_bucket_order": 1,
                "renewable_period": 1,
                "renewable_period_order": 1,
                "residual_load_mw": 1,
                "price_spike": 1
            }
        },
        {
            "$merge": {
                "into": ZONE_HOURLY_METRICS,
                "on": ["zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert"
            }
        }
    ]

    list(db[PRICES].aggregate(pipeline, allowDiskUse=True))

def prepare(db):
    create_raw_indexes(db)

    prepare_tmp_generation_zone_hour(db)
    build_tmp_generation_zone_hour(db)

    prepare_zone_hourly_metrics(db)
    build_zone_hourly_metrics(db)

    print("zone_hourly_metrics count:", db[ZONE_HOURLY_METRICS].count_documents({}))