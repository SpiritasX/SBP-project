from app.benchmark import timed_query
from dateutil.relativedelta import relativedelta

renewable_types = ["Wind Onshore", "Wind Offshore", "Solar"]


@timed_query("Query 1")
def query1(db, start_time, end_time):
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
                "generation_mw": 1,
                "is_renewable": {
                    "$in": [
                        "$psr_type",
                        renewable_types
                    ]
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
                            "$is_renewable",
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
                        { "$eq": ["$total_generation_mw", 0] },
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
            "$lookup": {
                "from": "prices",
                "let": {
                    "price_zone": "$zone",
                    "price_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", start_time ] },
                                    { "$lt": [ "$timestamp", end_time ] },
                                    { "$eq": ["$zone", "$$price_zone"] },
                                    { "$eq": ["$timestamp", "$$price_timestamp"] }
                                ]
                            }
                        }
                    },
                    {
                        "$project": {
                            "_id": 0,
                            "price_eur_mwh": 1
                        }
                    }
                ],
                "as": "price"
            }
        },
        {
            "$unwind": "$price"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "renewable_generation_mw": 1,
                "total_generation_mw": 1,
                "renewable_share_pct": 1,
                "price_eur_mwh": "$price.price_eur_mwh"
            }
        },
        {
            "$addFields": {
                "renewable_share_bucket": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": ["$renewable_share_pct", 10] },
                                "then": "0% to 10%"
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 25] },
                                "then": "10% to 25%"
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 50] },
                                "then": "25% to 50%"
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 75] },
                                "then": "50% to 75%"
                            }
                        ],
                        "default": "75% to 100%"
                    }
                },
                "bucket_order": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": ["$renewable_share_pct", 10] },
                                "then": 0
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 25] },
                                "then": 1
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 50] },
                                "then": 2
                            },
                            {
                                "case": { "$lt": ["$renewable_share_pct", 75] },
                                "then": 3
                            }
                        ],
                        "default": 4
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "renewable_share_bucket": "$renewable_share_bucket"
                },
                "bucket_order": { "$min": "$bucket_order" },
                "count": { "$sum": 1 },
                "avg_renewable_share_pct": { "$avg": "$renewable_share_pct" },
                "avg_renewable_generation_mw": { "$avg": "$renewable_generation_mw" },
                "avg_total_generation_mw": { "$avg": "$total_generation_mw" },
                "avg_price_eur_mwh": { "$avg": "$price_eur_mwh" },
                "min_price_eur_mwh": { "$min": "$price_eur_mwh" },
                "max_price_eur_mwh": { "$max": "$price_eur_mwh" }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "renewable_share_bucket": "$_id.renewable_share_bucket",
                "bucket_order": 1,
                "count": 1,
                "avg_renewable_share_pct": 1,
                "avg_renewable_generation_mw": 1,
                "avg_total_generation_mw": 1,
                "avg_price_eur_mwh": 1,
                "min_price_eur_mwh": 1,
                "max_price_eur_mwh": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "bucket_order": 1
            }
        }
    ]

    return list(db.generation_by_type.aggregate(pipeline))

@timed_query("Query 2")
def query2(db, start_time, end_time):
    low_renewable_threshold = 25
    spike_threshold = 120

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
                "generation_mw": 1,
                "psr_type": 1,
                "is_renewable": {
                    "$in": [
                        "$psr_type",
                        renewable_types
                    ]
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
                            "$is_renewable",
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
            "$lookup": {
                "from": "prices",
                "let": {
                    "price_timestamp": "$timestamp",
                    "price_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", start_time ] },
                                    { "$lt": [ "$timestamp", end_time ] },
                                    { "$eq": [ "$timestamp", "$$price_timestamp" ] },
                                    { "$eq": [ "$zone", "$$price_zone" ] }
                                ]
                            }
                        }
                    }
                ],
                "as": "price"
            }
        },
        {
            "$unwind": "$price"
        },
        {
            "$addFields": {
                "price_value": "$price.price_eur_mwh",
                "renewable_period": {
                    "$cond": [
                        { "$lt": [ "$renewable_share_pct", low_renewable_threshold ] },
                        "Low renewable",
                        "Normal/high renewable"
                    ]
                },
                "period_order": {
                    "$cond": [
                        { "$lt": [ "$renewable_share_pct", low_renewable_threshold ] },
                        0,
                        1
                    ]
                },
                "is_spike": {
                    "$cond": [
                        { "$gt": [ "$price.price_eur_mwh", spike_threshold ] },
                        1,
                        0
                    ]
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "renewable_period": "$renewable_period"
                },
                "period_order": {
                    "$min": "$period_order"
                },
                "count": {
                    "$sum": 1
                },
                "avg_renewable_share_pct": {
                    "$avg": "$renewable_share_pct"
                },
                "avg_renewable_generation_mw": {
                    "$avg": "$renewable_generation_mw"
                },
                "avg_total_generation_mw": {
                    "$avg": "$total_generation_mw"
                },
                "avg_price": {
                    "$avg": "$price_value"
                },
                "min_price": {
                    "$min": "$price_value"
                },
                "max_price": {
                    "$max": "$price_value"
                },
                "spike_count": {
                    "$sum": "$is_spike"
                }
            }
        },
        {
            "$addFields": {
                "spike_rate": {
                    "$divide": [ "$spike_count", "$count" ]
                },
                "spike_rate_pct": {
                    "$multiply": [
                        { "$divide": [ "$spike_count", "$count" ] },
                        100
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "renewable_period": "$_id.renewable_period",
                "period_order": 1,
                "count": 1,
                "avg_renewable_share_pct": 1,
                "avg_renewable_generation_mw": 1,
                "avg_total_generation_mw": 1,
                "avg_price": 1,
                "min_price": 1,
                "max_price": 1,
                "spike_count": 1,
                "spike_rate": 1,
                "spike_rate_pct": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "period_order": 1
            }
        }
    ]

    return list(db.generation_by_type.aggregate(pipeline))

@timed_query("Query 3")
def query3(db, start_time, end_time):
    previous_start_time = start_time - relativedelta(years=1)
    previous_end_time = end_time - relativedelta(years=1)
    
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
            "$lookup": {
                "from": "prices",
                "let": {
                    "current_timestamp": "$timestamp",
                    "current_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": [ "$timestamp", previous_start_time ] },
                                    { "$lt": [ "$timestamp", previous_end_time ] },
                                    { "$eq": [ "$zone", "$$current_zone" ] },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            {
                                                "$dateSubtract": {
                                                    "startDate": "$$current_timestamp",
                                                    "unit": "year",
                                                    "amount": 1
                                                }
                                            }
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "previous_price"
            }
        },
        {
            "$unwind": "$previous_price"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "current_price": "$price_eur_mwh",
                "previous_price": "$previous_price.price_eur_mwh"
            }
        },
        {
            "$sort": {
                "zone": 1,
                "timestamp": 1
            }
        }
        # {
        #     "$limit": 1
        # }
    ]

    results = list(db.prices.aggregate(pipeline))

    return results

@timed_query("Query 4")
def query4(db, start_time, end_time):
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
            "$lookup": {
                "from": "load_forecast",
                "let": {
                    "actual_timestamp": "$timestamp",
                    "actual_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$eq": [ "$timestamp", "$$actual_timestamp" ] },
                                    { "$eq": [ "$zone", "$$actual_zone" ] }
                                ]
                            }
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
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "actual_load": "$actual_load_mw",
                "forecast_load": "$load_forecast.forecast_load_mw",
                "error": {
                    "$subtract": [ "$actual_load_mw", "$load_forecast.forecast_load_mw" ]
                },
                "error_pct": {
                    "$cond": [
                        { "$eq": [ "$load_forecast.forecast_load_mw", 0 ] },
                        None,
                        {
                            "$multiply": [
                                {
                                    "$divide": [
                                        { "$abs": { "$subtract": [ "$actual_load_mw", "$load_forecast.forecast_load_mw" ] } },
                                        "$load_forecast.forecast_load_mw"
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
            "$addFields": {
                "error_bucket": {
                    "$switch": {
                        "branches": [
                            {
                                "case": { "$lt": [ "$error_pct", 2 ] },
                                "then": "< 2%"
                            },
                            {
                                "case": { "$lt": [ "$error_pct", 5 ] },
                                "then": "2% to 5%"
                            },
                            {
                                "case": { "$lt": [ "$error_pct", 10 ] },
                                "then": "5% to 10%"
                            },
                        ],
                        "default": "> 10%"
                    }
                }
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "price_timestamp": "$timestamp",
                    "price_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$eq": [ "$timestamp", "$$price_timestamp" ] },
                                    { "$eq": [ "$zone", "$$price_zone" ] }
                                ]
                            }
                        }
                    }
                ],
                "as": "price"
            }
        },
        {
            "$unwind": "$price"
        },
        {
            "$addFields": {
                "price_value": "$price.price_eur_mwh",
                "is_spike": {
                    "$cond": [
                        { "$gt": [ "$price.price_eur_mwh", 120 ] },
                        1,
                        0
                    ]
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "error_bucket": "$error_bucket"
                },
                "count": { "$sum": 1 },
                "avg_price": { "$avg": "$price.price_eur_mwh" },
                "max_price": { "$max": "$price.price_eur_mwh" },
                "spike_count": { "$sum": "$is_spike" }
            }
        },
        {
            "$addFields": {
                "spike_rate": { "$divide": [ "$spike_count", "$count" ] },
                "spike_rate_pct": {
                    "$multiply": [
                        { "$divide": [ "$spike_count", "$count" ] },
                        100
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "error_bucket": "$_id.error_bucket",
                "count": 1,
                "avg_price": 1,
                "max_price": 1,
                "spike_count": 1,
                "spike_rate": 1,
                "spike_rate_pct": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "error_bucket": 1
            }
        }
    ]

    return list(db.actual_load.aggregate(pipeline))

@timed_query("Query 5")
def query5(db, start_time, end_time):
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
            "$lookup": {
                "from": "actual_load",
                "let": {
                    "actual_timestamp": "$timestamp",
                    "actual_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": ["$timestamp", start_time] },
                                    { "$lt": ["$timestamp", end_time] },
                                    { "$eq": [ "$timestamp", "$$actual_timestamp" ] },
                                    { "$eq": [ "$zone", "$$actual_zone" ] }
                                ]
                            }
                        }
                    }
                ],
                "as": "load"
            }
        },
        {
            "$unwind": "$load"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "generation_mw": 1,
                "psr_type": 1,
                "actual_load_mw": "$load.actual_load_mw"
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp"
                },
                "actual_load_mw": { "$first": "$actual_load_mw" },
                "renewable_generation_mw": {
                    "$sum": {
                        "$cond": [
                            {
                                "$in": [
                                    "$psr_type",
                                    renewable_types
                                ]
                            },
                            "$generation_mw",
                            0
                        ]
                    }
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "actual_load_mw": 1,
                "residual_load_mw": {
                    "$subtract": [ "$actual_load_mw", "$renewable_generation_mw" ]
                }
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "price_timestamp": "$timestamp",
                    "price_zone": "$zone"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    { "$gte": ["$timestamp", start_time] },
                                    { "$lt": ["$timestamp", end_time] },
                                    { "$eq": [ "$timestamp", "$$price_timestamp" ] },
                                    { "$eq": [ "$zone", "$$price_zone" ] }
                                ]
                            }
                        }
                    }
                ],
                "as": "price"
            }
        },
        {
            "$unwind": "$price"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "actual_load_mw": 1,
                "residual_load_mw": 1,
                "price_eur_mwh": "$price.price_eur_mwh"
            }
        },
        {
            "$sort": {
                "zone": 1,
                "timestamp": 1
            }
        }
    ]

    return list(db.generation_by_type.aggregate(pipeline))