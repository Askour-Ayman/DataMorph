"""Optional listing checks, independent of the main dashboard."""

import pandas as pd
from schema import dates_of
from cleaning import unusual


def is_rental(df):
    return {"listing_id", "price_per_night", "room_type", "city"}.issubset(df.columns)


def rental_checks(d):
    flags = pd.DataFrame(index=d.index)
    if (
        "rating" in d
        and "number_of_reviews" in d
        and pd.api.types.is_numeric_dtype(d.number_of_reviews)
    ):
        no_review = d.number_of_reviews.eq(0)
        flags["no_reviews"] = no_review
        flags["missing_rating_with_reviews"] = d.rating.isna() & d.number_of_reviews.gt(
            0
        )
    if "listed_date" in d:
        dates = dates_of(d.listed_date.astype(str))
        flags["missing_or_invalid_date"] = dates.isna()
    flags["check_id"] = d.listing_id.isna() | d.listing_id.duplicated(keep=False)
    if pd.api.types.is_numeric_dtype(d.price_per_night):
        flags["unusual_price"] = unusual(d.price_per_night)[0]
        flags["invalid_price"] = d.price_per_night.isna() | d.price_per_night.le(0)
    if "occupancy_rate" in d and pd.api.types.is_numeric_dtype(d.occupancy_rate):
        flags["invalid_occupancy"] = (
            d.occupancy_rate.notna() & ~d.occupancy_rate.between(0, 100)
        )
    return flags


def marked(df):
    if not is_rental(df):
        return df
    flags = rental_checks(df)
    return df.assign(
        **{
            "dm_" + col: flags[col].astype(int)
            for col in flags
            if "dm_" + col not in df
        }
    )
