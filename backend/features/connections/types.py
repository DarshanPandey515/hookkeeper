from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID


class Provider(StrEnum):
    STRIPE = "stripe"
    RAZORPAY = "razorpay"
    SHOPIFY = "shopify"
    GITHUB = "github"


@dataclass(frozen=True)
class SourceSigningConfiguration:
    id: UUID
    provider: Provider
    secret: str = field(repr=False)


@dataclass(frozen=True)
class Destination:
    id: UUID
    url: str
    paused: bool
    builtin_receiver: str | None
