from app.benchmark import timed_query


@timed_query("High renewable hours and net exports by zone")
def high_renewable_net_exports(db):
    pipeline = [
        {
            "$match": {
                "psr_type": {
                    "$in": ["Solar", "Wind Offshore", "Wind Onshore"]
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp"
                },
                "total_renewable_mw": {
                    "$sum": "$generation_mw"
                }
            }
        },
        {
            "$setWindowFields": {
                "partitionBy": "$_id.zone",
                "sortBy": {
                    "total_renewable_mw": -1
                },
                "output": {
                    "rank_in_zone": {
                        "$documentNumber": {}
                    },
                    "total_rows_in_zone": {
                        "$count": {}
                    }
                }
            }
        },
        {
            "$addFields": {
                "top_20_cutoff": {
                    "$ceil": {
                        "$multiply": ["$total_rows_in_zone", 0.2]
                    }
                }
            }
        },
        {
            "$addFields": {
                "high_renewable": {
                    "$lte": ["$rank_in_zone", "$top_20_cutoff"]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "high_renewable": 1
            }
        },
        {
            "$lookup": {
                "from": "physical_flows",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$or": [
                                            {
                                                "$eq": [
                                                    "$from_zone",
                                                    "$$current_zone"
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    "$to_zone",
                                                    "$$current_zone"
                                                ]
                                            }
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "matching_exports"
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "high_renewable": 1,
                "net_export_mw": {
                    "$sum": {
                        "$map": {
                            "input": "$matching_exports",
                            "in": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            "$$this.from_zone",
                                            "$zone"
                                        ]
                                    },
                                    "$$this.physical_flow_mw",
                                    {
                                        "$multiply": [
                                            "$$this.physical_flow_mw",
                                            -1
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_renewable": "$high_renewable"
                },
                "total_hours": {
                    "$sum": 1
                },
                "exporter_hours": {
                    "$sum": {
                        "$cond": [
                            {
                                "$gt": ["$net_export_mw", 0]
                            },
                            1,
                            0
                        ]
                    }
                },
                "average_net_export": {
                    "$avg": "$net_export_mw"
                }
            }
        },
        {
            "$addFields": {
                "probability_of_being_net_exporter": {
                    "$divide": [
                        "$exporter_hours",
                        "$total_hours"
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_renewable": "$_id.high_renewable",
                "average_net_export": 1,
                "probability_of_being_net_exporter": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_renewable": -1
            }
        }
    ]


    return list(
        db.generation_by_type.aggregate(
            pipeline,
        )
    )


@timed_query("High residual load hours and net imports by zone")
def high_residual_load_net_imports(db):
    pipeline = [
        {
            "$match": {
                "psr_type": {
                    "$in": ["Solar", "Wind Onshore", "Wind Offshore"]
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp"
                },
                "renewable_sources": {
                    "$sum": "$generation_mw"
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "renewable_sources": 1
            }
        },
        {
            "$lookup": {
                "from": "actual_load",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$zone",
                                            "$$current_zone"
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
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
                "renewable_sources": 1,
                "actual_load": "$load.actual_load_mw"
            }
        },
        {
            "$addFields": {
                "residual_load": {
                    "$subtract": [
                        "$actual_load",
                        "$renewable_sources"
                    ]
                }
            }
        },
        {
            "$setWindowFields": {
                "partitionBy": "$zone",
                "sortBy": {
                    "residual_load": -1
                },
                "output": {
                    "rank": {
                        "$documentNumber": {}
                    },
                    "total_rows_in_zone": {
                        "$count": {}
                    }
                }
            }
        },
        {
            "$addFields": {
                "top_20_cutoff": {
                    "$ceil": {
                        "$multiply": [
                            "$total_rows_in_zone",
                            0.2
                        ]
                    }
                }
            }
        },
        {
            "$addFields": {
                "high_residual_load": {
                    "$lte": [
                        "$rank",
                        "$top_20_cutoff"
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "high_residual_load": 1
            }
        },
        {
            "$lookup": {
                "from": "physical_flows",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$or": [
                                            {
                                                "$eq": [
                                                    "$from_zone",
                                                    "$$current_zone"
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    "$to_zone",
                                                    "$$current_zone"
                                                ]
                                            }
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "matching_flows"
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "high_residual_load": 1,
                "net_import_mw": {
                    "$sum": {
                        "$map": {
                            "input": "$matching_flows",
                            "in": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            "$$this.to_zone",
                                            "$zone"
                                        ]
                                    },
                                    "$$this.physical_flow_mw",
                                    {
                                        "$multiply": [
                                            "$$this.physical_flow_mw",
                                            -1
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_residual_load": "$high_residual_load"
                },
                "total_hours": {
                    "$sum": 1
                },
                "importer_hours": {
                    "$sum": {
                        "$cond": [
                            {
                                "$gt": [
                                    "$net_import_mw",
                                    0
                                ]
                            },
                            1,
                            0
                        ]
                    }
                },
                "average_net_import": {
                    "$avg": "$net_import_mw"
                }
            }
        },
        {
            "$addFields": {
                "probability_of_being_net_importer": {
                    "$divide": [
                        "$importer_hours",
                        "$total_hours"
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_residual_load": "$_id.high_residual_load",
                "average_net_import": {
                    "$round": [
                        "$average_net_import",
                        2
                    ]
                },
                "probability_of_being_net_importer": {
                    "$round": [
                        "$probability_of_being_net_importer",
                        4
                    ]
                }
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_residual_load": -1
            }
        }
    ]


    return list(
        db.generation_by_type.aggregate(
            pipeline,
        )
    )

@timed_query("Negative or very low prices during renewable-rich net-export hours")
def low_prices_during_renewable_exports(db):
    LOW_PRICE_THRESHOLD = 10  # EUR/MWh, adjust if you want

    pipeline = [
        {
            "$match": {
                "psr_type": {
                    "$in": ["Solar", "Wind Offshore", "Wind Onshore"]
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "timestamp": "$timestamp"
                },
                "total_renewable_mw": {
                    "$sum": "$generation_mw"
                }
            }
        },
        {
            "$setWindowFields": {
                "partitionBy": "$_id.zone",
                "sortBy": {
                    "total_renewable_mw": -1
                },
                "output": {
                    "rank_in_zone": {
                        "$documentNumber": {}
                    },
                    "total_rows_in_zone": {
                        "$count": {}
                    }
                }
            }
        },
        {
            "$addFields": {
                "top_20_cutoff": {
                    "$ceil": {
                        "$multiply": ["$total_rows_in_zone", 0.2]
                    }
                }
            }
        },
        {
            "$addFields": {
                "high_renewable": {
                    "$lte": ["$rank_in_zone", "$top_20_cutoff"]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "timestamp": "$_id.timestamp",
                "total_renewable_mw": 1,
                "high_renewable": 1
            }
        },
        {
            "$lookup": {
                "from": "physical_flows",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    },
                                    {
                                        "$or": [
                                            {
                                                "$eq": [
                                                    "$from_zone",
                                                    "$$current_zone"
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    "$to_zone",
                                                    "$$current_zone"
                                                ]
                                            }
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "matching_flows"
            }
        },
        {
            "$addFields": {
                "net_export_mw": {
                    "$sum": {
                        "$map": {
                            "input": "$matching_flows",
                            "in": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            "$$this.from_zone",
                                            "$zone"
                                        ]
                                    },
                                    "$$this.physical_flow_mw",
                                    {
                                        "$multiply": [
                                            "$$this.physical_flow_mw",
                                            -1
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        },
        {
            "$addFields": {
                "net_exporter": {
                    "$gt": ["$net_export_mw", 0]
                }
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$zone",
                                            "$$current_zone"
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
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
                "as": "matching_price"
            }
        },
        {
            "$unwind": "$matching_price"
        },
        {
            "$addFields": {
                "price_eur_mwh": "$matching_price.price_eur_mwh"
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_renewable": "$high_renewable",
                    "net_exporter": "$net_exporter"
                },
                "total_hours": {
                    "$sum": 1
                },
                "negative_price_hours": {
                    "$sum": {
                        "$cond": [
                            {
                                "$lt": ["$price_eur_mwh", 0]
                            },
                            1,
                            0
                        ]
                    }
                },
                "very_low_price_hours": {
                    "$sum": {
                        "$cond": [
                            {
                                "$lte": ["$price_eur_mwh", LOW_PRICE_THRESHOLD]
                            },
                            1,
                            0
                        ]
                    }
                },
                "average_price": {
                    "$avg": "$price_eur_mwh"
                },
                "average_net_export": {
                    "$avg": "$net_export_mw"
                },
                "average_renewable_generation": {
                    "$avg": "$total_renewable_mw"
                }
            }
        },
        {
            "$addFields": {
                "probability_of_negative_price": {
                    "$divide": [
                        "$negative_price_hours",
                        "$total_hours"
                    ]
                },
                "probability_of_very_low_price": {
                    "$divide": [
                        "$very_low_price_hours",
                        "$total_hours"
                    ]
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_renewable": "$_id.high_renewable",
                "net_exporter": "$_id.net_exporter",
                "total_hours": 1,
                "average_renewable_generation": 1,
                "average_net_export": 1,
                "average_price": 1,
                "probability_of_negative_price": 1,
                "probability_of_very_low_price": 1
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_renewable": -1,
                "net_exporter": -1
            }
        }
    ]

    return list(
        db.generation_by_type.aggregate(
            pipeline
        )
    )

from app.benchmark import timed_query


@timed_query("Flows from cheaper to more expensive zones")
def flows_from_cheaper_to_expensive_zones(db):
    pipeline = []


    pipeline.extend([
        {
            "$match": {
                "to_zone": {
                    "$in": ["DE_LU", "DK_1", "FR", "ES"]
                },
                "from_zone": {
                    "$in": ["DE_LU", "DK_1", "FR", "ES"]
                }
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "current_from_zone": "$from_zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$zone",
                                            "$$current_from_zone"
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "from_price"
            }
        },
        {
            "$lookup": {
                "from": "prices",
                "let": {
                    "current_to_zone": "$to_zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$zone",
                                            "$$current_to_zone"
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$timestamp",
                                            "$$current_timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "to_price"
            }
        },
        {
            "$match": {
                "from_price.0": {
                    "$exists": True
                },
                "to_price.0": {
                    "$exists": True
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "timestamp": 1,
                "from_zone": 1,
                "to_zone": 1,
                "physical_flow_mw": 1,
                "from_price": {
                    "$first": "$from_price.price_eur_mwh"
                },
                "to_price": {
                    "$first": "$to_price.price_eur_mwh"
                }
            }
        },
        {
            "$addFields": {
                "cheap_to_expensive": {
                    "$lte": [
                        "$from_price",
                        "$to_price"
                    ]
                },
                "price_spread": {
                    "$subtract": [
                        "$to_price",
                        "$from_price"
                    ]
                }
            }
        },
        {
            "$group": {
                "_id": "$cheap_to_expensive",
                "number_of_transfers": {
                    "$sum": 1
                },
                "average_flow_mw": {
                    "$avg": "$physical_flow_mw"
                },
                "average_price_spread": {
                    "$avg": "$price_spread"
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "cheap_to_expensive": "$_id",
                "number_of_transfers": 1,
                "average_flow_mw": {
                    "$round": [
                        "$average_flow_mw",
                        2
                    ]
                },
                "average_price_spread": {
                    "$round": [
                        "$average_price_spread",
                        2
                    ]
                }
            }
        },
        {
            "$sort": {
                "cheap_to_expensive": -1
            }
        }
    ])

    return list(
        db.physical_flows.aggregate(
            pipeline
        )
    )


@timed_query("High forecast load error and net imports by zone")
def high_forecast_load_error_net_imports(db):
    pipeline = []

    pipeline.extend([
        {
            "$lookup": {
                "from": "load_forecast",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$eq": [
                                            "$$current_zone",
                                            "$zone"
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$$current_timestamp",
                                            "$timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "matching_load_forecasts"
            }
        },
        {
            "$unwind": "$matching_load_forecasts"
        },
        {
            "$project": {
                "_id": 0,
                "zone": 1,
                "timestamp": 1,
                "actual_load_mw": 1,
                "load_forecast_mw": "$matching_load_forecasts.forecast_load_mw"
            }
        },
        {
            "$addFields": {
                "forecast_load_error": {
                    "$subtract": [
                        "$actual_load_mw",
                        "$load_forecast_mw"
                    ]
                }
            }
        },
        {
            "$setWindowFields": {
                "partitionBy": "$zone",
                "sortBy": {
                    "forecast_load_error": -1
                },
                "output": {
                    "hour_rank": {
                        "$rank": {}
                    },
                    "number_of_rows": {
                        "$count": {}
                    }
                }
            }
        },
        {
            "$addFields": {
                "cutoff": {
                    "$ceil": {
                        "$multiply": [
                            "$number_of_rows",
                            0.2
                        ]
                    }
                }
            }
        },
        {
            "$addFields": {
                "high_forecast_load_error": {
                    "$cond": [
                        {
                            "$lte": [
                                "$hour_rank",
                                "$cutoff"
                            ]
                        },
                        1,
                        0
                    ]
                }
            }
        },
        {
            "$lookup": {
                "from": "physical_flows",
                "let": {
                    "current_zone": "$zone",
                    "current_timestamp": "$timestamp"
                },
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {
                                        "$or": [
                                            {
                                                "$eq": [
                                                    "$$current_zone",
                                                    "$from_zone"
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    "$$current_zone",
                                                    "$to_zone"
                                                ]
                                            }
                                        ]
                                    },
                                    {
                                        "$eq": [
                                            "$$current_timestamp",
                                            "$timestamp"
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                ],
                "as": "matching_flows"
            }
        },
        {
            "$addFields": {
                "net_imports_mw": {
                    "$sum": {
                        "$map": {
                            "input": "$matching_flows",
                            "as": "flow",
                            "in": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            "$$flow.to_zone",
                                            "$zone"
                                        ]
                                    },
                                    "$$flow.physical_flow_mw",
                                    {
                                        "$multiply": [
                                            "$$flow.physical_flow_mw",
                                            -1
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "high_forecast_load_error": "$high_forecast_load_error",
                    "zone": "$zone"
                },
                "number_of_hours": {
                    "$sum": 1
                },
                "net_importer_hours": {
                    "$sum": {
                        "$cond": [
                            {
                                "$gt": [
                                    "$net_imports_mw",
                                    0
                                ]
                            },
                            1,
                            0
                        ]
                    }
                },
                "average_net_imports_mw": {
                    "$avg": "$net_imports_mw"
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_forecast_load_error": "$_id.high_forecast_load_error",
                "number_of_hours": 1,
                "average_net_imports_mw": {
                    "$round": [
                        "$average_net_imports_mw",
                        2
                    ]
                },
                "probability_of_being_net_importer": {
                    "$round": [
                        {
                            "$divide": [
                                "$net_importer_hours",
                                "$number_of_hours"
                            ]
                        },
                        4
                    ]
                }
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_forecast_load_error": -1
            }
        }
    ])

    return list(
        db.actual_load.aggregate(
            pipeline
        )
    )