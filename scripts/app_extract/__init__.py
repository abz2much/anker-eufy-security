"""Reads the settings generator's app inputs from the eufy Android app's own files."""


class ExtractError(Exception):
    """The app, or a fact we carry for it, is not what the extractor knows; ``causes`` lists
    everything found."""

    def __init__(self, *causes: str) -> None:
        super().__init__("\n".join(causes))
        self.causes = causes
