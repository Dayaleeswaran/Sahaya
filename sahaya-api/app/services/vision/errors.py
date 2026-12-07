class VisionError(Exception):
    """A safe message that can be returned through any channel."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status
