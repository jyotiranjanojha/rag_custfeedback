"""Run as: python load_data.py "C:\\Users\\jojha\\Downloads\\gold_reviews.csv"

Loads CSV rows into ReviewBatch table.
"""
import sys
import pandas as pd
from db import init_db, engine
from models import ReviewBatch
from sqlmodel import Session


def load_csv(path: str):
    df = pd.read_csv(path)
    init_db()
    with Session(engine) as session:
        for _, row in df.iterrows():
            batch = ReviewBatch(
                product_id=str(row.get("product_id")),
                product_name=str(row.get("product_name")),
                category=row.get("category"),
                total_reviews=int(row.get("total_reviews")) if not pd.isna(row.get("total_reviews")) else None,
                avg_rating=float(row.get("avg_rating")) if not pd.isna(row.get("avg_rating")) else None,
                test_case_type=row.get("test_case_type"),
                edge_case_description=row.get("edge_case_description"),
                reviews_text=row.get("reviews_text"),
            )
            session.add(batch)
        session.commit()
    print("Loaded", len(df), "rows from", path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python load_data.py <csv-path>")
        sys.exit(1)
    load_csv(sys.argv[1])
