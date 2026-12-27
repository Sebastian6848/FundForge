"""Keep standalone analytics imports independent of providers and database setup."""

__all__ = ["DataGateway", "FundForge"]


def __getattr__(name):
    if name == "DataGateway":
        from .data.gateway import DataGateway

        return DataGateway
    if name == "FundForge":
        from .sdk import FundForge

        return FundForge
    raise AttributeError(name)
