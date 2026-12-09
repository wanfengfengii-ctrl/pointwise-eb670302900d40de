class ArchiveError(Exception):
    """An archive operation has a controlled failure."""


class InvalidBatch(ArchiveError):
    """The input cannot be committed as a recording batch."""


class Capacity(ArchiveError):
    """The active recording section is full."""


class Corrupt(ArchiveError):
    """An archive control record or committed batch is damaged."""


class NotReady(ArchiveError):
    """The sealed run is not available to the delivery device."""


class Unavailable(ArchiveError):
    """The specified committed recording cannot be read."""
