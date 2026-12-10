=======
History
=======

0.0.1 (2021-05-29)
------------------

* First release on PyPI.


0.0.6 (2021-05-30)
------------------
* Basic set of Text & Number matchers

1.0.0 (2021-05-30)
------------------
* Better testing and refactoring in the spirit of DRY

1.1.0 (2021-05-30)
------------------
* Adding existence logic: None, NotNone, NoneOrEmpty, NotNoneOrEmpty


1.1.3 (2021-05-30)
------------------
* Added options to convert None to int value for numeric comparisons

2.0.0 (2026-12-09)
------------------
* Python 3.12 is now the oldest supported version; tested through 3.15.
* ``click`` and ``PyHamcrest`` are lower bounds (``>=8.2``, ``>=2.1``), no
  longer pinned to one minor version.
* The ``dev`` extra is gone; development tools are a uv dependency group.
* Removed ``deftlariat.core.__version__`` (it was a stale ``0.0.1``); use
  ``deftlariat.__version__``.
* ``alabaster`` is no longer a runtime dependency.
* The public API has type annotations. ``NumberComparer.get_record_value``
  is annotated ``-> object`` (it was ``-> int``, which was wrong).
* Fixed: ``NumberComparer`` with ``CLOSE_TO`` raised ``TypeError`` when the
  ``(number, delta)`` tuple came in a one-item list.
* Fixed: ``DictMatchers`` with ``HAS_ENTRIES`` raised ``TypeError`` for more
  than one key, value pair when the field held a list of dicts.

