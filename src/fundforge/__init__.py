"""Keep standalone analytics imports independent of providers and database setup."""

__all__ = ["FundForge"]


def __getattr__(name):
    if name == "FundForge":
        from .sdk import FundForge

        return FundForge
    raise AttributeError(name)
