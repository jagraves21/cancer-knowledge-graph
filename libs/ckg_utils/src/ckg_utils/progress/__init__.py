"""Progress reporting for long jobs, kept apart from any display library.

Library code takes a ``Progress`` and reports to it; the default does
nothing, so tests and quiet callers pay nothing. Scripts pass a
``TqdmProgress`` to draw bars. ``tqdm`` is imported only when a
``TqdmProgress`` is made, so it is not a dependency of this package;
install it where bars are wanted.
"""

from .reporters import Progress, TqdmProgress


__all__ = ["Progress", "TqdmProgress"]
