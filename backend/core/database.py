from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from pathlib import Path
import os

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection — CUSTOM_MONGO_URL overrides the platform-provisioned MONGO_URL
# so external / UAT databases can be used without touching the system key.
mongo_url = os.environ.get('CUSTOM_MONGO_URL') or os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

async def close_db_connection():
    client.close()
