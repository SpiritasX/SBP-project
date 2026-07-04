from pymongo import MongoClient, ASCENDING, UpdateOne, UpdateMany
from pymongo.errors import CollectionInvalid
import os


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "SBP")

ZONES = ["DE_LU", "DK_1", "FR", "ES"]

LOW_PRICE_THRESHOLD = 10.0

PRICES = "prices"
ACTUAL_LOAD = "actual_load"
LOAD_FORECAST = "load_forecast"
GENERATION_BY_TYPE = "generation_by_type"
PHYSICAL_FLOWS = "physical_flows"

ZONE_HOURLY_METRICS = "zone_hourly_metrics"
FLOW_HOURLY_ENRICHED = "flow_hourly_enriched"

TMP_RENEWABLE_BY_ZONE_HOUR = "_tmp_renewable_by_zone_hour"
TMP_FLOW_BY_ZONE_HOUR = "_tmp_flow_by_zone_hour"


def create_collection_if_missing(db, collection_name):
    try:
        db.create_collection(collection_name)
    except CollectionInvalid:
        pass


def create_raw_indexes(db):
    print("Creating indexes on raw collections...")

    db[PRICES].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_prices_zone_timestamp",
    )

    db[ACTUAL_LOAD].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_actual_load_zone_timestamp",
    )

    db[LOAD_FORECAST].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_load_forecast_zone_timestamp",
    )

    db[GENERATION_BY_TYPE].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING), ("psr_type", ASCENDING)],
        name="idx_generation_zone_timestamp_psr",
    )

    db[GENERATION_BY_TYPE].create_index(
        [("psr_type", ASCENDING), ("zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_generation_psr_zone_timestamp",
    )

    db[PHYSICAL_FLOWS].create_index(
        [("from_zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_physical_flows_from_timestamp",
    )

    db[PHYSICAL_FLOWS].create_index(
        [("to_zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_physical_flows_to_timestamp",
    )

    db[PHYSICAL_FLOWS].create_index(
        [("from_zone", ASCENDING), ("to_zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_physical_flows_from_to_timestamp",
    )


def prepare_temp_collections(db):
    print("Preparing temporary collections...")

    db[TMP_RENEWABLE_BY_ZONE_HOUR].drop()
    db[TMP_FLOW_BY_ZONE_HOUR].drop()

    create_collection_if_missing(db, TMP_RENEWABLE_BY_ZONE_HOUR)
    create_collection_if_missing(db, TMP_FLOW_BY_ZONE_HOUR)

    db[TMP_RENEWABLE_BY_ZONE_HOUR].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_tmp_renewable_zone_timestamp",
    )

    db[TMP_FLOW_BY_ZONE_HOUR].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_tmp_flow_zone_timestamp",
    )


def build_tmp_renewable_by_zone_hour(db):
    print("Building renewable generation by zone-hour...")

    pipeline = [
        {
            "$match": {
                "zone": {"$in": ZONES},
                "psr_type": {"$in": ["Solar", "Wind Offshore", "Wind Onshore"]},
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp",
                },
                "solar_mw": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$psr_type", "Solar"]},
                            "$generation_mw",
                            0,
                        ]
                    }
                },
                "wind_offshore_mw": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$psr_type", "Wind Offshore"]},
                            "$generation_mw",
                            0,
                        ]
                    }
                },
                "wind_onshore_mw": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$psr_type", "Wind Onshore"]},
                            "$generation_mw",
                            0,
                        ]
                    }
                },
                "total_renewable_mw": {"$sum": "$generation_mw"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "solar_mw": 1,
                "wind_offshore_mw": 1,
                "wind_onshore_mw": 1,
                "total_renewable_mw": 1,
            }
        },
        {
            "$merge": {
                "into": TMP_RENEWABLE_BY_ZONE_HOUR,
                "on": ["zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]

    list(db[GENERATION_BY_TYPE].aggregate(pipeline, allowDiskUse=True))


def build_tmp_flow_by_zone_hour(db):
    print("Building import/export flow totals by zone-hour...")

    pipeline = [
        {
            "$match": {
                "$or": [
                    {"from_zone": {"$in": ZONES}},
                    {"to_zone": {"$in": ZONES}},
                ]
            }
        },
        {
            "$project": {
                "records": {
                    "$concatArrays": [
                        {
                            "$cond": [
                                {"$in": ["$from_zone", ZONES]},
                                [
                                    {
                                        "zone": "$from_zone",
                                        "timestamp": "$timestamp",
                                        "gross_export_mw": "$physical_flow_mw",
                                        "gross_import_mw": 0,
                                    }
                                ],
                                [],
                            ]
                        },
                        {
                            "$cond": [
                                {"$in": ["$to_zone", ZONES]},
                                [
                                    {
                                        "zone": "$to_zone",
                                        "timestamp": "$timestamp",
                                        "gross_export_mw": 0,
                                        "gross_import_mw": "$physical_flow_mw",
                                    }
                                ],
                                [],
                            ]
                        },
                    ]
                }
            }
        },
        {
            "$unwind": "$records"
        },
        {
            "$group": {
                "_id": {
                    "zone": "$records.zone",
                    "timestamp": "$records.timestamp",
                },
                "gross_export_mw": {
                    "$sum": "$records.gross_export_mw",
                },
                "gross_import_mw": {
                    "$sum": "$records.gross_import_mw",
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "gross_export_mw": 1,
                "gross_import_mw": 1,
            }
        },
        {
            "$merge": {
                "into": TMP_FLOW_BY_ZONE_HOUR,
                "on": ["zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]

    list(db[PHYSICAL_FLOWS].aggregate(pipeline, allowDiskUse=True))

def prepare_zone_hourly_metrics_collection(db):
    print("Preparing zone_hourly_metrics...")

    db[ZONE_HOURLY_METRICS].drop()
    create_collection_if_missing(db, ZONE_HOURLY_METRICS)

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_zone_hourly_metrics_zone_timestamp",
    )


def build_zone_hourly_metrics(db):
    print("Building zone_hourly_metrics...")

    def run_pipeline(label, source_collection, pipeline):
        print(f"  - {label}...")
        list(db[source_collection].aggregate(pipeline, allowDiskUse=True))

    base_pipeline = [
        {
            "$match": {
                "zone": {"$in": ZONES},
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
            }
        },
        {
            "$unionWith": {
                "coll": LOAD_FORECAST,
                "pipeline": [
                    {"$match": {"zone": {"$in": ZONES}}},
                    {"$project": {"_id": 0, "zone": 1, "timestamp": 1}},
                ],
            }
        },
        {
            "$unionWith": {
                "coll": PRICES,
                "pipeline": [
                    {"$match": {"zone": {"$in": ZONES}}},
                    {"$project": {"_id": 0, "zone": 1, "timestamp": 1}},
                ],
            }
        },
        {
            "$unionWith": {
                "coll": TMP_RENEWABLE_BY_ZONE_HOUR,
                "pipeline": [
                    {"$match": {"zone": {"$in": ZONES}}},
                    {"$project": {"_id": 0, "zone": 1, "timestamp": 1}},
                ],
            }
        },
        {
            "$unionWith": {
                "coll": TMP_FLOW_BY_ZONE_HOUR,
                "pipeline": [
                    {"$match": {"zone": {"$in": ZONES}}},
                    {"$project": {"_id": 0, "zone": 1, "timestamp": 1}},
                ],
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp",
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",

                "price_eur_mwh": {"$literal": None},
                "actual_load_mw": {"$literal": None},
                "forecast_load_mw": {"$literal": None},
                "forecast_load_error_mw": {"$literal": None},

                "solar_mw": {"$literal": 0},
                "wind_offshore_mw": {"$literal": 0},
                "wind_onshore_mw": {"$literal": 0},
                "total_renewable_mw": {"$literal": 0},

                "residual_load_mw": {"$literal": None},

                "gross_import_mw": {"$literal": 0},
                "gross_export_mw": {"$literal": 0},
                "net_import_mw": {"$literal": 0},
                "net_export_mw": {"$literal": 0},

                "net_importer": {"$literal": False},
                "net_exporter": {"$literal": False},
                "negative_price": {"$literal": False},
                "very_low_price": {"$literal": False},

                "high_renewable": {"$literal": False},
                "high_residual_load": {"$literal": False},
                "high_forecast_load_error": {"$literal": False},

                "has_actual_load": {"$literal": False},
                "has_load_forecast": {"$literal": False},
                "has_price": {"$literal": False},
                "has_renewable_data": {"$literal": False},
                "has_flow_data": {"$literal": False},
            }
        },
        {
            "$merge": {
                "into": ZONE_HOURLY_METRICS,
                "on": ["zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]

    run_pipeline(
        label="creating base zone-hour rows",
        source_collection=ACTUAL_LOAD,
        pipeline=base_pipeline,
    )

    def merge_single_value(source_collection, source_field, target_field, has_field):
        pipeline = [
            {
                "$match": {
                    "zone": {"$in": ZONES},
                }
            },
            {
                "$group": {
                    "_id": {
                        "zone": "$zone",
                        "timestamp": "$timestamp",
                    },
                    target_field: {
                        "$avg": f"${source_field}",
                    },
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "zone": "$_id.zone",
                    "timestamp": "$_id.timestamp",
                    target_field: 1,
                }
            },
            {
                "$merge": {
                    "into": ZONE_HOURLY_METRICS,
                    "on": ["zone", "timestamp"],
                    "whenMatched": [
                        {
                            "$set": {
                                target_field: f"$$new.{target_field}",
                                has_field: True,
                            }
                        }
                    ],
                    "whenNotMatched": "discard",
                }
            },
        ]

        run_pipeline(
            label=f"merging {target_field}",
            source_collection=source_collection,
            pipeline=pipeline,
        )

    merge_single_value(
        source_collection=ACTUAL_LOAD,
        source_field="actual_load_mw",
        target_field="actual_load_mw",
        has_field="has_actual_load",
    )

    merge_single_value(
        source_collection=LOAD_FORECAST,
        source_field="forecast_load_mw",
        target_field="forecast_load_mw",
        has_field="has_load_forecast",
    )

    merge_single_value(
        source_collection=PRICES,
        source_field="price_eur_mwh",
        target_field="price_eur_mwh",
        has_field="has_price",
    )

    renewable_pipeline = [
        {
            "$match": {
                "zone": {"$in": ZONES},
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "solar_mw": {"$ifNull": ["$solar_mw", 0]},
                "wind_offshore_mw": {"$ifNull": ["$wind_offshore_mw", 0]},
                "wind_onshore_mw": {"$ifNull": ["$wind_onshore_mw", 0]},
                "total_renewable_mw": {"$ifNull": ["$total_renewable_mw", 0]},
            }
        },
        {
            "$merge": {
                "into": ZONE_HOURLY_METRICS,
                "on": ["zone", "timestamp"],
                "whenMatched": [
                    {
                        "$set": {
                            "solar_mw": "$$new.solar_mw",
                            "wind_offshore_mw": "$$new.wind_offshore_mw",
                            "wind_onshore_mw": "$$new.wind_onshore_mw",
                            "total_renewable_mw": "$$new.total_renewable_mw",
                            "has_renewable_data": True,
                        }
                    }
                ],
                "whenNotMatched": "discard",
            }
        },
    ]

    run_pipeline(
        label="merging renewable generation",
        source_collection=TMP_RENEWABLE_BY_ZONE_HOUR,
        pipeline=renewable_pipeline,
    )

    flow_pipeline = [
        {
            "$match": {
                "zone": {"$in": ZONES},
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "gross_import_mw": {"$ifNull": ["$gross_import_mw", 0]},
                "gross_export_mw": {"$ifNull": ["$gross_export_mw", 0]},
            }
        },
        {
            "$merge": {
                "into": ZONE_HOURLY_METRICS,
                "on": ["zone", "timestamp"],
                "whenMatched": [
                    {
                        "$set": {
                            "gross_import_mw": "$$new.gross_import_mw",
                            "gross_export_mw": "$$new.gross_export_mw",
                            "has_flow_data": True,
                        }
                    }
                ],
                "whenNotMatched": "discard",
            }
        },
    ]

    run_pipeline(
        label="merging flow totals",
        source_collection=TMP_FLOW_BY_ZONE_HOUR,
        pipeline=flow_pipeline,
    )

    print("  - calculating derived fields...")

    db[ZONE_HOURLY_METRICS].update_many(
        {},
        [
            {
                "$set": {
                    "gross_import_mw": {"$ifNull": ["$gross_import_mw", 0]},
                    "gross_export_mw": {"$ifNull": ["$gross_export_mw", 0]},
                    "solar_mw": {"$ifNull": ["$solar_mw", 0]},
                    "wind_offshore_mw": {"$ifNull": ["$wind_offshore_mw", 0]},
                    "wind_onshore_mw": {"$ifNull": ["$wind_onshore_mw", 0]},
                    "total_renewable_mw": {"$ifNull": ["$total_renewable_mw", 0]},
                }
            },
            {
                "$set": {
                    "net_import_mw": {
                        "$subtract": ["$gross_import_mw", "$gross_export_mw"]
                    },
                    "net_export_mw": {
                        "$subtract": ["$gross_export_mw", "$gross_import_mw"]
                    },
                    "residual_load_mw": {
                        "$cond": [
                            {
                                "$and": [
                                    "$has_actual_load",
                                    "$has_renewable_data",
                                ]
                            },
                            {
                                "$subtract": [
                                    "$actual_load_mw",
                                    "$total_renewable_mw",
                                ]
                            },
                            None,
                        ]
                    },
                    "forecast_load_error_mw": {
                        "$cond": [
                            {
                                "$and": [
                                    "$has_actual_load",
                                    "$has_load_forecast",
                                ]
                            },
                            {
                                "$subtract": [
                                    "$actual_load_mw",
                                    "$forecast_load_mw",
                                ]
                            },
                            None,
                        ]
                    },
                }
            },
            {
                "$set": {
                    "net_importer": {"$gt": ["$net_import_mw", 0]},
                    "net_exporter": {"$gt": ["$net_export_mw", 0]},
                    "negative_price": {
                        "$cond": [
                            "$has_price",
                            {"$lt": ["$price_eur_mwh", 0]},
                            False,
                        ]
                    },
                    "very_low_price": {
                        "$cond": [
                            "$has_price",
                            {"$lte": ["$price_eur_mwh", LOW_PRICE_THRESHOLD]},
                            False,
                        ]
                    },
                    "high_renewable": False,
                    "high_residual_load": False,
                    "high_forecast_load_error": False,
                }
            },
        ],
    )

    print("zone_hourly_metrics build complete.")

def set_top_20_flag(db, source_field, flag_field, base_filter):
    print(f"Setting {flag_field} using ranked top 20 percent of {source_field}...")

    collection = db[ZONE_HOURLY_METRICS]

    collection.update_many({}, {"$set": {flag_field: False}})

    pipeline = [
        {
            "$match": {
                "$and": [
                    base_filter,
                    {source_field: {"$ne": None}},
                ]
            }
        },
        {
            "$setWindowFields": {
                "partitionBy": "$zone",
                "sortBy": {
                    source_field: -1,
                },
                "output": {
                    "rank_in_zone": {"$documentNumber": {}},
                    "total_rows_in_zone": {"$count": {}},
                },
            }
        },
        {
            "$addFields": {
                "top_20_cutoff": {
                    "$ceil": {
                        "$multiply": [
                            "$total_rows_in_zone",
                            0.2,
                        ]
                    }
                }
            }
        },
        {
            "$match": {
                "$expr": {
                    "$lte": [
                        "$rank_in_zone",
                        "$top_20_cutoff",
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
            }
        },
    ]

    operations = []
    flagged_count = 0

    for document in collection.aggregate(pipeline, allowDiskUse=True):
        operations.append(
            UpdateOne(
                {
                    "zone": document["zone"],
                    "timestamp": document["timestamp"],
                },
                {
                    "$set": {
                        flag_field: True,
                    }
                },
            )
        )

        if len(operations) >= 1000:
            result = collection.bulk_write(operations, ordered=False)
            flagged_count += result.modified_count
            operations = []

    if operations:
        result = collection.bulk_write(operations, ordered=False)
        flagged_count += result.modified_count

    print(f"{flag_field} documents marked true: {flagged_count}")


def add_top_20_flags(db):
    print("Adding top-20 percent analytical flags...")

    set_top_20_flag(
        db=db,
        source_field="total_renewable_mw",
        flag_field="high_renewable",
        base_filter={"has_renewable_data": True},
    )

    set_top_20_flag(
        db=db,
        source_field="residual_load_mw",
        flag_field="high_residual_load",
        base_filter={
            "has_renewable_data": True,
            "has_actual_load": True,
        },
    )

    set_top_20_flag(
        db=db,
        source_field="forecast_load_error_mw",
        flag_field="high_forecast_load_error",
        base_filter={
            "has_actual_load": True,
            "has_load_forecast": True,
        },
    )


def prepare_flow_hourly_enriched_collection(db):
    print("Preparing flow_hourly_enriched...")

    db[FLOW_HOURLY_ENRICHED].drop()
    create_collection_if_missing(db, FLOW_HOURLY_ENRICHED)

    db[FLOW_HOURLY_ENRICHED].create_index(
        [("from_zone", ASCENDING), ("to_zone", ASCENDING), ("timestamp", ASCENDING)],
        unique=True,
        name="uidx_flow_enriched_from_to_timestamp",
    )

    db[FLOW_HOURLY_ENRICHED].create_index(
        [("from_zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_flow_enriched_from_timestamp",
    )

    db[FLOW_HOURLY_ENRICHED].create_index(
        [("to_zone", ASCENDING), ("timestamp", ASCENDING)],
        name="idx_flow_enriched_to_timestamp",
    )


def build_flow_hourly_enriched(db):
    print("Building flow_hourly_enriched...")

    flow_collection = db[FLOW_HOURLY_ENRICHED]

    print("  - creating internal flow rows...")

    base_pipeline = [
        {
            "$match": {
                "from_zone": {"$in": ZONES},
                "to_zone": {"$in": ZONES},
            }
        },
        {
            "$group": {
                "_id": {
                    "from_zone": "$from_zone",
                    "to_zone": "$to_zone",
                    "timestamp": "$timestamp",
                },
                "physical_flow_mw": {"$sum": "$physical_flow_mw"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "timestamp": "$_id.timestamp",
                "from_zone": "$_id.from_zone",
                "to_zone": "$_id.to_zone",
                "physical_flow_mw": 1,
                "from_price_eur_mwh": {"$literal": None},
                "to_price_eur_mwh": {"$literal": None},
                "price_spread_eur_mwh": {"$literal": None},
                "cheap_to_expensive": {"$literal": None},
            }
        },
        {
            "$merge": {
                "into": FLOW_HOURLY_ENRICHED,
                "on": ["from_zone", "to_zone", "timestamp"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]

    list(db[PHYSICAL_FLOWS].aggregate(base_pipeline, allowDiskUse=True))

    def bulk_update_prices(price_side):
        if price_side == "from":
            print("  - adding from-zone prices...")
            match_zone_field = "from_zone"
            target_price_field = "from_price_eur_mwh"
        else:
            print("  - adding to-zone prices...")
            match_zone_field = "to_zone"
            target_price_field = "to_price_eur_mwh"

        operations = []
        matched_count = 0
        modified_count = 0

        cursor = db[PRICES].find(
            {"zone": {"$in": ZONES}},
            {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "price_eur_mwh": 1,
            },
        )

        for price_doc in cursor:
            operations.append(
                UpdateMany(
                    {
                        match_zone_field: price_doc["zone"],
                        "timestamp": price_doc["timestamp"],
                    },
                    {
                        "$set": {
                            target_price_field: price_doc["price_eur_mwh"],
                        }
                    },
                )
            )

            if len(operations) >= 1000:
                result = flow_collection.bulk_write(operations, ordered=False)
                matched_count += result.matched_count
                modified_count += result.modified_count
                operations = []

        if operations:
            result = flow_collection.bulk_write(operations, ordered=False)
            matched_count += result.matched_count
            modified_count += result.modified_count

        print(f"    matched: {matched_count}, modified: {modified_count}")

    bulk_update_prices("from")
    bulk_update_prices("to")

    print("  - calculating price spreads...")

    flow_collection.update_many(
        {
            "from_price_eur_mwh": {"$ne": None},
            "to_price_eur_mwh": {"$ne": None},
        },
        [
            {
                "$set": {
                    "price_spread_eur_mwh": {
                        "$subtract": [
                            "$to_price_eur_mwh",
                            "$from_price_eur_mwh",
                        ]
                    }
                }
            },
            {
                "$set": {
                    "cheap_to_expensive": {
                        "$gte": [
                            "$price_spread_eur_mwh",
                            0,
                        ]
                    }
                }
            },
        ],
    )

    print("  - removing rows with missing prices...")

    delete_result = flow_collection.delete_many(
        {
            "$or": [
                {"from_price_eur_mwh": None},
                {"to_price_eur_mwh": None},
            ]
        }
    )

    print(f"    removed rows with missing prices: {delete_result.deleted_count}")
    print("flow_hourly_enriched build complete.")
def create_derived_indexes(db):
    print("Creating indexes on derived collections...")

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_renewable", ASCENDING)],
        name="idx_metrics_zone_high_renewable",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_residual_load", ASCENDING)],
        name="idx_metrics_zone_high_residual_load",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_forecast_load_error", ASCENDING)],
        name="idx_metrics_zone_high_forecast_load_error",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_renewable", ASCENDING), ("net_exporter", ASCENDING)],
        name="idx_metrics_zone_high_renewable_net_exporter",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_residual_load", ASCENDING), ("net_importer", ASCENDING)],
        name="idx_metrics_zone_high_residual_net_importer",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("zone", ASCENDING), ("high_forecast_load_error", ASCENDING), ("net_importer", ASCENDING)],
        name="idx_metrics_zone_high_forecast_error_net_importer",
    )

    db[ZONE_HOURLY_METRICS].create_index(
        [("has_renewable_data", ASCENDING), ("has_price", ASCENDING)],
        name="idx_metrics_has_renewable_has_price",
    )

    db[FLOW_HOURLY_ENRICHED].create_index(
        [("cheap_to_expensive", ASCENDING)],
        name="idx_flow_enriched_cheap_to_expensive",
    )

    db[FLOW_HOURLY_ENRICHED].create_index(
        [("timestamp", ASCENDING)],
        name="idx_flow_enriched_timestamp",
    )


def print_collection_counts(db):
    print()
    print("Final collection counts:")
    print(f"{ZONE_HOURLY_METRICS}: {db[ZONE_HOURLY_METRICS].count_documents({})}")
    print(f"{FLOW_HOURLY_ENRICHED}: {db[FLOW_HOURLY_ENRICHED].count_documents({})}")
    print(f"{TMP_RENEWABLE_BY_ZONE_HOUR}: {db[TMP_RENEWABLE_BY_ZONE_HOUR].count_documents({})}")
    print(f"{TMP_FLOW_BY_ZONE_HOUR}: {db[TMP_FLOW_BY_ZONE_HOUR].count_documents({})}")


def print_sample_documents(db):
    print()
    print("Sample zone_hourly_metrics document:")
    sample_metric = db[ZONE_HOURLY_METRICS].find_one({}, {"_id": 0})
    print(sample_metric)

    print()
    print("Sample flow_hourly_enriched document:")
    sample_flow = db[FLOW_HOURLY_ENRICHED].find_one({}, {"_id": 0})
    print(sample_flow)


def main():
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]

    print(f"Connected database: {DB_NAME}")
    print(f"Collections before build: {db.list_collection_names()}")
    print()

    create_raw_indexes(db)

    prepare_temp_collections(db)
    build_tmp_renewable_by_zone_hour(db)
    build_tmp_flow_by_zone_hour(db)

    prepare_zone_hourly_metrics_collection(db)
    build_zone_hourly_metrics(db)
    add_top_20_flags(db)

    prepare_flow_hourly_enriched_collection(db)
    build_flow_hourly_enriched(db)

    create_derived_indexes(db)

    print_collection_counts(db)
    print_sample_documents(db)

    print()
    print("Done.")


if __name__ == "__main__":
    main()
