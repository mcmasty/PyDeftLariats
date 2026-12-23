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

3.0.0 (2026-12-09)
------------------
The matchers were redesigned. This is a breaking change.

* Match values are given when a matcher is built, and every matcher is used
  as ``matcher.is_match(data_record)``. Before: ``EqualTo('name').is_match('Ann', record)``.
  Now: ``EqualTo('name', 'Ann').is_match(record)``. ``DictMatchers`` takes its
  values after the matcher type and no longer needs ``data_record=``.
* New: ``AnyOf``, ``AllOf`` and ``Not`` combine filters, and can be nested.
  ``DataFilter`` is the base class of everything that has ``is_match``.
* Wrong match values raise when the matcher is built, not when it is used:
  ``TypeError`` for the wrong kind of value, ``ValueError`` for an empty value
  or the wrong number of values. Empty values raised ``NotImplementedError``
  before. An unsupported ``MatcherType`` still raises ``NotImplementedError``.
* ``EqualTo`` and ``TextComparer`` treat a tuple, a set and a frozenset like a
  list: any one of the values may match. A tuple used to be compared as one
  value. A single value no longer has to be wrapped in a list
  (``EqualTo('age', 5)``), and ``TextComparer`` casts every value to ``str``.
* ``TextComparer`` with ``CONTAINS_STRING_IN_ORDER`` and several values now
  checks that the field contains all of them in the order given, each one
  after the end of the one before. It used to match when any one of them was
  present, in any order.
* ``TextComparer.match_values`` holds the values as text, which is what is
  compared.
* ``EqualTo`` with a list of choices, on a field that holds a list, also
  matches when the field as a whole equals one of the choices.
* ``DictMatchers``: ``HAS_ENTRY`` takes exactly one entry (use ``HAS_ENTRIES``
  for more); dicts can be matched against a field that holds a list of dicts;
  a key given twice is two conditions; a PyHamcrest matcher works as a key
  against a dict field too; an empty dict, and a key that no dict can hold,
  are rejected.
* ``NumberComparer`` rejects text, None and collections when it is built;
  ``CLOSE_TO`` takes only a pair of real numbers, as a tuple or a list. The
  number, or the pair, may come in a one-item tuple as well as a one-item list.
* ``repr`` of a matcher shows the call that builds it, values included. Two
  matchers are equal only when their values are equal too, and for
  ``NumberComparer`` also ``convert_none_to``. ``get_key_val`` is unchanged
  and does not tell such matchers apart.
* ``deftlariat.core`` defines ``__all__``, so ``from deftlariat import *`` no
  longer exports ``logging``, ``Enum`` or the PyHamcrest functions.
* Removed ``pull_val``.

3.0.1 (2026-12-12)
------------------
* License metadata now says ``GPL-3.0-or-later`` (an SPDX expression), which
  is what the notice shipped with every release has always granted. The old
  classifier said version 3 only. The licence itself has not changed.
* ``LICENSE`` holds the full text of the GNU General Public License, version
  3. It used to hold only the short notice, which is now in the README.
* Added ``.readthedocs.yaml``, which Read the Docs needs to build the
  documentation, and a ``docs`` dependency group for it.

4.0.0 (2026-12-22)
------------------
This is a breaking change for Python 3.12 and 3.13, which stay on 3.0.1.

* Python 3.14 is now the oldest supported version; tested through 3.15.
