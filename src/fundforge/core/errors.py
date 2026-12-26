class ServiceError(Exception):
    """Expected application failure with the API error payload."""

    def __init__(self, payload: dict, status: int):
        super().__init__(payload["error"])
        self.payload = payload
        self.status = status
