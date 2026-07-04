from app.benchmark import timed_query
from dateutil.relativedelta import relativedelta

@timed_query("Query 1 optimized")
def query1_optimized(db, start_time, end_time):
    pipeline = [
        {
            "$match": {
                "timestamp": {
                    "$gte": start_time,
                    "$lt": end_time
                },
                "renewable_share_pct": {
                    "$ne": None
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "renewable_share_bucket": "$renewable_share_bucket"
                },
                "bucket_order": { "$min": "$renewable_bucket_order" },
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

    return list(db.zone_hourly_metrics.aggregate(pipeline))

@timed_query("Query 2 optimized")
def query2_optimized(db, start_time, end_time):
    pipeline = [
        {
            "$match": {
                "timestamp": {
                    "$gte": start_time,
                    "$lt": end_time
                },
                "renewable_share_pct": {
                    "$ne": None
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "renewable_period": "$renewable_period"
                },
                "period_order": { "$min": "$renewable_period_order" },
                "count": { "$sum": 1 },
                "avg_renewable_share_pct": { "$avg": "$renewable_share_pct" },
                "avg_renewable_generation_mw": { "$avg": "$renewable_generation_mw" },
                "avg_total_generation_mw": { "$avg": "$total_generation_mw" },
                "avg_price": { "$avg": "$price_eur_mwh" },
                "min_price": { "$min": "$price_eur_mwh" },
                "max_price": { "$max": "$price_eur_mwh" },
                "spike_count": { "$sum": "$price_spike" }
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

    return list(db.zone_hourly_metrics.aggregate(pipeline))

@timed_query("Query 3 optimized")
def query3_optimized(db, start_time, end_time):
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
            "$addFields": {
                "day": {
                    "$dateTrunc": {
                        "date": "$timestamp",
                        "unit": "day"
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "day": "$day"
                },
                "current_avg_price": {
                    "$avg": "$price_eur_mwh"
                },
                "current_min_price": {
                    "$min": "$price_eur_mwh"
                },
                "current_max_price": {
                    "$max": "$price_eur_mwh"
                },
                "current_hour_count": {
                    "$sum": 1
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "day": "$_id.day",
                "current_avg_price": 1,
                "current_min_price": 1,
                "current_max_price": 1,
                "current_hour_count": 1,
                "previous_day": {
                    "$dateSubtract": {
                        "startDate": "$_id.day",
                        "unit": "year",
                        "amount": 1
                    }
                }
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "current_zone": "$zone",
                    "previous_day": "$previous_day"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$gte": [
                                            "$timestamp",
                                            previous_start_time
                                        ]
                                    },
                                    {
                                        "$lt": [
                                            "$timestamp",
                                            previous_end_time
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$zone",
                                            "$$current_zone"
                                        ]
                                    },
                                    {
                                        "$gte": [
                                            "$timestamp",
                                            "$$previous_day"
                                        ]
                                    },
                                    {
                                        "$lt": [
                                            "$timestamp",
                                            {
                                                "$dateAdd": {
                                                    "startDate": "$$previous_day",
                                                    "unit": "day",
                                                    "amount": 1
                                                }
                                            }
                                        ]
                                    }
                                ]
                            }
                        }
                    },
                    {
                        "$group": {
                            "_id": None,
                            "previous_avg_price": {
                                "$avg": "$price_eur_mwh"
                            },
                            "previous_min_price": {
                                "$min": "$price_eur_mwh"
                            },
                            "previous_max_price": {
                                "$max": "$price_eur_mwh"
                            },
                            "previous_hour_count": {
                                "$sum": 1
                            }
                        }
                    },
                    {
                        "$project": {
                            "_id": 0,
                            "previous_avg_price": 1,
                            "previous_min_price": 1,
                            "previous_max_price": 1,
                            "previous_hour_count": 1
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
            "$addFields": {
                "previous_avg_price": "$previous_price.previous_avg_price",
                "previous_min_price": "$previous_price.previous_min_price",
                "previous_max_price": "$previous_price.previous_max_price",
                "previous_hour_count": "$previous_price.previous_hour_count",
                "price_change_eur_mwh": {
                    "$subtract": [
                        "$current_avg_price",
                        "$previous_price.previous_avg_price"
                    ]
                },
                "price_change_pct": {
                    "$cond": [
                        {
                            "$eq": [
                                "$previous_price.previous_avg_price",
                                0
                            ]
                        },
                        None,
                        {
                            "$multiply": [
                                {
                                    "$divide": [
                                        {
                                            "$subtract": [
                                                "$current_avg_price",
                                                "$previous_price.previous_avg_price"
                                            ]
                                        },
                                        "$previous_price.previous_avg_price"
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
            "$project": {
                "_id": 0,
                "zone": 1,
                "day": 1,
                "current_avg_price": 1,
                "previous_avg_price": 1,
                "price_change_eur_mwh": 1,
                "price_change_pct": 1,
                "current_min_price": 1,
                "current_max_price": 1,
                "previous_min_price": 1,
                "previous_max_price": 1,
                "current_hour_count": 1,
                "previous_hour_count": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "day": 1
            }
        }
    ]

    results = list(db.prices.aggregate(pipeline))

    return results

@timed_query("Query 4 optimized")
def query4_optimized(db, start_time, end_time):
    pipeline = [
        {
            "$match": {
                "timestamp": {
                    "$gte": start_time,
                    "$lt": end_time
                },
                "forecast_load_error_pct": {
                    "$ne": None
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "error_bucket": "$forecast_error_bucket"
                },
                "bucket_order": { "$min": "$forecast_error_bucket_order" },
                "count": { "$sum": 1 },
                "avg_price": { "$avg": "$price_eur_mwh" },
                "max_price": { "$max": "$price_eur_mwh" },
                "spike_count": { "$sum": "$price_spike" }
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
                "error_bucket": "$_id.error_bucket",
                "bucket_order": 1,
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
                "bucket_order": 1
            }
        }
    ]

    return list(db.zone_hourly_metrics.aggregate(pipeline))

@timed_query("Query 5 optimized")
def query5_optimized(db, start_time, end_time):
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
                "actual_load_mw": 1,
                "residual_load_mw": 1,
                "price_eur_mwh": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "timestamp": 1
            }
        }
    ]

    return list(db.zone_hourly_metrics.aggregate(pipeline))