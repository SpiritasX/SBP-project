from app.benchmark import timed_query


@timed_query("High renewable hours and net exports by zone")
def high_renewable_net_exports(db):
    pipeline = [
        {
            "$match": {
                "has_renewable_data": True,
                "has_flow_data": True,
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_renewable": "$high_renewable",
                },
                "total_hours": {
                    "$sum": 1,
                },
                "exporter_hours": {
                    "$sum": {
                        "$cond": [
                            "$net_exporter",
                            1,
                            0,
                        ]
                    }
                },
                "average_net_export": {
                    "$avg": "$net_export_mw",
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_renewable": "$_id.high_renewable",
                "average_net_export": {
                    "$round": [
                        "$average_net_export",
                        2,
                    ]
                },
                "probability_of_being_net_exporter": {
                    "$round": [
                        {
                            "$divide": [
                                "$exporter_hours",
                                "$total_hours",
                            ]
                        },
                        4,
                    ]
                },
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_renewable": -1,
            }
        },
    ]

    return list(
        db.zone_hourly_metrics.aggregate(
            pipeline,
        )
    )


@timed_query("High residual load hours and net imports by zone")
def high_residual_load_net_imports(db):
    pipeline = [
        {
            "$match": {
                "has_actual_load": True,
                "has_renewable_data": True,
                "has_flow_data": True,
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_residual_load": "$high_residual_load",
                },
                "total_hours": {
                    "$sum": 1,
                },
                "importer_hours": {
                    "$sum": {
                        "$cond": [
                            "$net_importer",
                            1,
                            0,
                        ]
                    }
                },
                "average_net_import": {
                    "$avg": "$net_import_mw",
                },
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
                        2,
                    ]
                },
                "probability_of_being_net_importer": {
                    "$round": [
                        {
                            "$divide": [
                                "$importer_hours",
                                "$total_hours",
                            ]
                        },
                        4,
                    ]
                },
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_residual_load": -1,
            }
        },
    ]

    return list(
        db.zone_hourly_metrics.aggregate(
            pipeline,
        )
    )


@timed_query("Negative or very low prices during renewable-rich net-export hours")
def low_prices_during_renewable_exports(db):
    pipeline = [
        {
            "$match": {
                "has_renewable_data": True,
                "has_price": True,
                "has_flow_data": True,
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_renewable": "$high_renewable",
                    "net_exporter": "$net_exporter",
                },
                "total_hours": {
                    "$sum": 1,
                },
                "negative_price_hours": {
                    "$sum": {
                        "$cond": [
                            "$negative_price",
                            1,
                            0,
                        ]
                    }
                },
                "very_low_price_hours": {
                    "$sum": {
                        "$cond": [
                            "$very_low_price",
                            1,
                            0,
                        ]
                    }
                },
                "average_price": {
                    "$avg": "$price_eur_mwh",
                },
                "average_net_export": {
                    "$avg": "$net_export_mw",
                },
                "average_renewable_generation": {
                    "$avg": "$total_renewable_mw",
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone": "$_id.zone",
                "high_renewable": "$_id.high_renewable",
                "net_exporter": "$_id.net_exporter",
                "total_hours": 1,
                "average_renewable_generation": {
                    "$round": [
                        "$average_renewable_generation",
                        2,
                    ]
                },
                "average_net_export": {
                    "$round": [
                        "$average_net_export",
                        2,
                    ]
                },
                "average_price": {
                    "$round": [
                        "$average_price",
                        2,
                    ]
                },
                "probability_of_negative_price": {
                    "$round": [
                        {
                            "$divide": [
                                "$negative_price_hours",
                                "$total_hours",
                            ]
                        },
                        4,
                    ]
                },
                "probability_of_very_low_price": {
                    "$round": [
                        {
                            "$divide": [
                                "$very_low_price_hours",
                                "$total_hours",
                            ]
                        },
                        4,
                    ]
                },
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_renewable": -1,
                "net_exporter": -1,
            }
        },
    ]

    return list(
        db.zone_hourly_metrics.aggregate(
            pipeline,
        )
    )


@timed_query("Flows from cheaper to more expensive zones")
def flows_from_cheaper_to_expensive_zones(db):
    pipeline = [
        {
            "$group": {
                "_id": "$cheap_to_expensive",
                "number_of_transfers": {
                    "$sum": 1,
                },
                "average_flow_mw": {
                    "$avg": "$physical_flow_mw",
                },
                "average_price_spread": {
                    "$avg": "$price_spread_eur_mwh",
                },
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
                        2,
                    ]
                },
                "average_price_spread": {
                    "$round": [
                        "$average_price_spread",
                        2,
                    ]
                },
            }
        },
        {
            "$sort": {
                "cheap_to_expensive": -1,
            }
        },
    ]

    return list(
        db.flow_hourly_enriched.aggregate(
            pipeline,
        )
    )


@timed_query("High forecast load error and net imports by zone")
def high_forecast_load_error_net_imports(db):
    pipeline = [
        {
            "$match": {
                "has_actual_load": True,
                "has_load_forecast": True,
                "has_flow_data": True,
            }
        },
        {
            "$group": {
                "_id": {
                    "zone": "$zone",
                    "high_forecast_load_error": "$high_forecast_load_error",
                },
                "number_of_hours": {
                    "$sum": 1,
                },
                "net_importer_hours": {
                    "$sum": {
                        "$cond": [
                            "$net_importer",
                            1,
                            0,
                        ]
                    }
                },
                "average_net_imports_mw": {
                    "$avg": "$net_import_mw",
                },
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
                        2,
                    ]
                },
                "probability_of_being_net_importer": {
                    "$round": [
                        {
                            "$divide": [
                                "$net_importer_hours",
                                "$number_of_hours",
                            ]
                        },
                        4,
                    ]
                },
            }
        },
        {
            "$sort": {
                "zone": 1,
                "high_forecast_load_error": -1,
            }
        },
    ]

    return list(
        db.zone_hourly_metrics.aggregate(
            pipeline,
        )
    )