import io
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import requests
import seaborn as sns
from boto3.dynamodb.conditions import Key

# Ensure matplotlib can run without a GUI in the container
matplotlib.use("Agg")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# Configuration from Environment Variables
NOAA_API   = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
STATION_ID = os.environ.get("STATION_ID", "8518750") # The Battery, NY
TABLE_NAME = "tide-tracking"
S3_BUCKET  = "ds5220-upw4ys-project2-bucket"
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

def fetch_noaa_data() -> dict:
    """Fetch the latest water level reading from the NOAA CO-OPS API."""
    params = {
        "station":   STATION_ID,
        "product":   "water_level", # Preliminary 6-minute water levels
        "datum":     "MLLW",        # Mandatory for water level products
        "time_zone": "gmt",
        "units":     "metric",
        "format":    "json",
        "date":      "latest"       # Last data point within 18 min
    }
    
    resp = requests.get(NOAA_API, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()["data"][0]
    
    return {
        "station_id":  STATION_ID,
        # Format timestamp for DynamoDB sort key
        "timestamp":   datetime.strptime(data["t"], "%Y-%m-%d %H:%M").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "water_level": Decimal(str(data["v"])),
        "flags":       data.get("f", "0,0,0")
    }

def fetch_history(table) -> pd.DataFrame:
    """Retrieve all stored records for the station from DynamoDB."""
    items, kwargs = [], dict(
        KeyConditionExpression=Key("station_id").eq(STATION_ID),
        ScanIndexForward=True, # Sort by timestamp ascending
    )
    while True:
        resp = table.query(**kwargs)
        items.extend(resp.get("Items", []))
        if "LastEvaluatedKey" not in resp:
            break
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

    if not items:
        return pd.DataFrame()

    df = pd.DataFrame(items)
    df["timestamp"]   = pd.to_datetime(df["timestamp"])
    df["water_level"] = df["water_level"].astype(float)
    return df.sort_values("timestamp").reset_index(drop=True)

def generate_visuals(df: pd.DataFrame):
    """Generate the plot and CSV required for the S3 website."""
    # 1. Create Plot
    sns.set_theme(style="darkgrid", context="talk")
    fig, ax = plt.subplots(figsize=(12, 6))
    
    sns.lineplot(data=df, x="timestamp", y="water_level", ax=ax, marker="o", color="#0077b6")
    ax.fill_between(df["timestamp"], df["water_level"], alpha=0.2, color="#0077b6")
    
    ax.set_title(f"Water Levels at The Battery, NY (Station {STATION_ID})\n"
                 f"Last Updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    ax.set_ylabel("Water Level (meters, MLLW)")
    ax.set_xlabel("Time (UTC)")
    
    plt.tight_layout()
    img_buf = io.BytesIO()
    fig.savefig(img_buf, format="png", dpi=150)
    img_buf.seek(0)
    plt.close(fig)
    
    # 2. Create CSV
    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    
    return img_buf, csv_buf

def push_to_s3(img_buf, csv_buf):
    """Upload plot.png and data.csv to the S3 bucket."""
    s3 = boto3.client("s3", region_name=AWS_REGION)
    
    # Upload Plot
    s3.put_object(
        Bucket=S3_BUCKET, 
        Key="plot.png", 
        Body=img_buf.getvalue(), 
        ContentType="image/png"
    )
    
    # Upload CSV
    s3.put_object(
        Bucket=S3_BUCKET, 
        Key="data.csv", 
        Body=csv_buf.getvalue(), 
        ContentType="text/csv"
    )
    log.info("Visuals and data file successfully updated on S3.")

def main():
    # Connect to AWS Resources
    db = boto3.resource("dynamodb", region_name=AWS_REGION)
    table = db.Table(TABLE_NAME)
    
    try:
        # Step 1: Fetch and save current data
        entry = fetch_noaa_data()
        table.put_item(Item=entry)
        log.info(f"Recorded new level: {entry['water_level']}m at {entry['timestamp']}")
        
        # Step 2: Fetch history and generate artifacts
        history_df = fetch_history(table)
        if len(history_df) >= 1:
            img, csv = generate_visuals(history_df)
            push_to_s3(img, csv)
        else:
            log.info("Insufficient data in DynamoDB to generate visuals.")
            
    except Exception as e:
        log.error(f"Pipeline failed: {e}")

if __name__ == "__main__":
    main()