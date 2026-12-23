from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class Product(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    id: int = Field(gt=0)

    name: str = Field(
        min_length=1,
    )

    price: float = Field(
        gt=0,
    )

    priceOld: float | None = Field(
        default=None,
        gt=0,
    )

    brand: str = Field(
        min_length=1,
    )

    rank: int = Field(
        gt=0,
    )

    imageUrl: HttpUrl

    productUrl: HttpUrl

    created: datetime
