"""MongoDB client setup using PyMongo."""

from pymongo import MongoClient

from app.core.config import MONGODB_DATABASE, MONGODB_URI

mongo_client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=3000,
)
mongo_database = mongo_client[MONGODB_DATABASE]
