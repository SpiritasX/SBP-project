from pymongo import MongoClient

def get_client() -> MongoClient:
    return MongoClient("mongodb://localhost:27017/")


def get_db(client: MongoClient):
    return client["SBP"]
