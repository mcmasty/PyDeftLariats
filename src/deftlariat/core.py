"""Data filters built on PyHamcrest matchers.

A data filter answers one question about a data record: does it match? The
question is fixed when the filter is built, so every filter is used the same
way::

    is_big = NumberComparer('total_holdings', MatcherType.GREATER_THAN_EQUAL_TO, 1000)
    is_big.is_match({'total_holdings': 18})  # False

Matchers are filters bound to one field of the record (the "match key").
``AnyOf``, ``AllOf`` and ``Not`` combine filters into bigger ones.

Wrong match values are reported when the filter is built, not when it is
used: ``TypeError`` for a value of the wrong kind, ``ValueError`` for an empty
value or the wrong number of values, and ``NotImplementedError`` for a
``MatcherType`` the class does not support.

A matcher never matches a record that lacks its field; ``AnythingMatcher``,
which does not look at the record, is the one exception. ``Not`` turns that
around: ``Not(EqualTo('name', 'Ann'))`` matches a record with no ``name``.
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Collection, Hashable, Mapping, Sequence, Sized
from enum import Enum
from typing import TYPE_CHECKING, Any, SupportsFloat

from hamcrest import (
    all_of,
    any_of,
    close_to,
    contains_string,
    equal_to,
    equal_to_ignoring_case,
    equal_to_ignoring_whitespace,
    greater_than,
    greater_than_or_equal_to,
    has_entries,
    has_entry,
    has_item,
    instance_of,
    is_not,
    less_than,
    less_than_or_equal_to,
    match_equality,
    none,
    not_none,
    starts_with,
)
from hamcrest.core.base_matcher import BaseMatcher
from hamcrest.core.matcher import Matcher as HamcrestMatcher

if TYPE_CHECKING:
    from hamcrest.core.description import Description

__all__ = [
    'AllOf',
    'AnyOf',
    'AnythingMatcher',
    'DataFilter',
    'DataRecord',
    'DictMatchers',
    'EqualTo',
    'ExistsMatchers',
    'Matcher',
    'MatcherType',
    'Not',
    'NothingMatcher',
    'NumberComparer',
    'TextComparer',
]

# A data record. Matchers look their field up in it by key.
type DataRecord = Mapping[Any, Any]

# The entries one dict must hold: (key, value) pairs.
type _Entries = tuple[tuple[object, object], ...]

# A (key, value) pair, and a (number, delta) pair.
_PAIR = 2


class MatcherType(Enum):
    """The kinds of comparison a matcher can make."""

    NOTHING = 'Nothing'
    ANYTHING = 'Anything'
    EQUAL_TO = 'EqualTo'
    STARTS_WITH = 'StartsWith'
    CONTAINS_STRING = 'ContainsString'
    CONTAINS_STRING_IN_ORDER = 'ContainsStringInOrder'
    EQUAL_TO_IGNORE_CASE = 'EqualToIgnoreCase'
    EQUAL_TO_IGNORE_WHITESPACE = 'EqualToIgnoreWhitespace'
    GREATER_THAN = 'GreaterThan'
    GREATER_THAN_EQUAL_TO = 'GreaterThanEqualTo'
    LESS_THAN = 'LessThan'
    LESS_THAN_EQUAL_TO = 'LessThanEqualTo'
    CLOSE_TO = 'CloseTo'
    NONE = 'None'
    NONE_OR_EMPTY = 'NoneOrEmpty'
    NOT_NONE = 'NotNone'
    NOT_NONE_OR_EMPTY = 'NotNoneOrEmpty'
    HAS_ENTRY = 'HasEntry'
    HAS_ENTRIES = 'HasEntries'


def _choices(match_values: object) -> tuple[object, ...] | frozenset[object] | None:
    """Return a copy of an "any one of these" collection, or None for a single value.

    A list, a tuple, a set and a frozenset are collections of choices. Anything
    else, a str, bytes or dict included, is one value.
    """
    if isinstance(match_values, list | tuple):
        return tuple(match_values)
    if isinstance(match_values, set | frozenset):
        return frozenset(match_values)
    return None


def _reject_empty(match_values: object, what: str) -> None:
    """Raise ValueError for an empty string or an empty collection."""
    if isinstance(match_values, Sized) and len(match_values) == 0:
        msg = f'Cannot use {what} to check for an empty value. Use None or Not_None.'
        raise ValueError(msg)


def _reject_unsupported(matcher_type: MatcherType, supported: Collection[MatcherType]) -> None:
    """Raise NotImplementedError for a matcher type the class does not support."""
    if matcher_type not in supported:
        msg = f'Matcher for {matcher_type} not implemented'
        raise NotImplementedError(msg)


def _require_filter(a_filter: object) -> None:
    """Raise TypeError for anything that is not a DataFilter."""
    if not isinstance(a_filter, DataFilter):
        msg = f'Expected a DataFilter, got {a_filter!r}'
        raise TypeError(msg)


class DataFilter(ABC):
    """Anything that can say whether a data record matches."""

    @abstractmethod
    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether ``data_record`` matches."""


class Matcher(DataFilter):
    """Base class of the matchers: one comparison on one field of a record.

    ``match_values`` holds the values the matcher was built with, or None for
    a matcher that takes none.
    """

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        self.matcher_type = MatcherType.NOTHING
        self.match_col_key = match_col_key
        self.match_values: object = None
        self.my_logger = logging.getLogger('matching')

    def validate_key_exists(self, data_record: DataRecord) -> bool:
        """Validate match-key-column exists in data record."""
        if self.match_col_key not in data_record:
            self.my_logger.warning(
                "'%s' not present in data record \n\n%s. Matcher will return False\n\n",
                self.match_col_key,
                data_record,
            )
            return False
        return True

    def get_key_val(self) -> frozenset[Hashable]:
        """Return the matcher type and match key as one hashable value.

        It does not tell apart two matchers that differ only in their match
        values. The matchers themselves are hashable and do.
        """
        return frozenset((self.matcher_type.value, self.match_col_key))

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        return [repr(self.match_col_key)]

    def _identity(self) -> tuple[object, ...]:
        """Return what two matchers of one class must share to be equal."""
        return (self.matcher_type, self.match_col_key, self.match_values)

    def __repr__(self) -> str:
        """Return the call that builds this matcher."""
        return f'{self.__class__.__name__}({", ".join(self._repr_args())})'

    def __str__(self) -> str:
        """Describe the matcher in a sentence."""
        return f'Matcher for {self.matcher_type.value!r} matching on field {self.match_col_key!r}'

    def __eq__(self, other: object) -> bool:
        """Compare class, matcher type, match key and match values."""
        if isinstance(other, Matcher) and other.__class__ is self.__class__:
            return self._identity() == other._identity()
        return NotImplemented

    def __hash__(self) -> int:
        """Hash on class, matcher type and match key.

        The match values are left out because they need not be hashable. Equal
        matchers still hash alike.
        """
        return hash((self.__class__, self.matcher_type, self.match_col_key))


class NothingMatcher(Matcher):
    """Matcher never successfully matches any input. Always returns False."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        super().__init__(match_col_key)
        self.matcher_type = MatcherType.NOTHING

    def is_match(self, data_record: object) -> bool:  # noqa: ARG002
        """Return False, whatever the record."""
        self.my_logger.info('No Matcher set, defaults to Nothing Matcher. Always False.')
        return False


class AnythingMatcher(Matcher):
    """Matcher always successfully matches any input. Always returns True."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        super().__init__(match_col_key)
        self.matcher_type = MatcherType.ANYTHING

    def is_match(self, data_record: object) -> bool:  # noqa: ARG002
        """Return True, whatever the record."""
        return True


class EqualTo(Matcher):
    """Check that the field equals a value. Values are compared as they are, with no casting."""

    def __init__(self, match_col_key: Hashable, match_values: object) -> None:
        """Bind the matcher to a field and to the value, or values, it must equal.

        - A list, tuple, set or frozenset: the field may equal any one of the
          values. When the field itself holds a list, the list as a whole or
          any item of it may equal any one of them.
        - Anything else: the field must equal it as a whole.

        Raises ValueError when ``match_values`` is an empty string or an empty
        collection.
        """
        super().__init__(match_col_key)
        self.matcher_type = MatcherType.EQUAL_TO
        _reject_empty(match_values, 'Equal To')

        choices = _choices(match_values)
        self._any_of = choices is not None
        self.my_matcher: HamcrestMatcher[Any]
        if choices is None:
            self.match_values = match_values
            self.my_matcher = equal_to(match_values)
        else:
            self.match_values = choices
            self.my_matcher = any_of(*(equal_to(choice) for choice in choices))
            # A field that holds a list is tried item by item, and as a whole
            # against the choices that are sequences themselves.
            list_choices = [
                equal_to(choice) for choice in choices if isinstance(choice, Sequence) and not isinstance(choice, str | bytes)
            ]
            self._list_field_matcher: HamcrestMatcher[Any] = any_of(has_item(self.my_matcher), *list_choices)

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        return [repr(self.match_col_key), repr(self.match_values)]

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field equals the value, or one of the values."""
        if not self.validate_key_exists(data_record):
            return False

        field = data_record[self.match_col_key]
        if self._any_of and isinstance(field, list):
            return match_equality(self._list_field_matcher) == field
        return match_equality(self.my_matcher) == field


class _ContainsInOrder(BaseMatcher[str]):
    """Match text that contains every one of ``texts``, each after the end of the one before.

    PyHamcrest's ``string_contains_in_order`` lets one occurrence count twice:
    it finds ``'id', 'id'`` in ``'id'``. This does not.
    """

    def __init__(self, texts: tuple[str, ...]) -> None:
        """Remember the texts to look for, in order."""
        self.texts = texts

    def _matches(self, item: str) -> bool:
        start = 0
        for text in self.texts:
            found = item.find(text, start)
            if found < 0:
                return False
            start = found + len(text)
        return True

    def describe_to(self, description: Description) -> None:
        """Describe the matcher for a PyHamcrest mismatch message."""
        description.append_text('a string containing, in order, ').append_text(', '.join(map(repr, self.texts)))


# The comparisons where any one of several values may match.
_TEXT_MATCHERS: dict[MatcherType, Callable[[str], HamcrestMatcher[str]]] = {
    MatcherType.STARTS_WITH: starts_with,
    MatcherType.CONTAINS_STRING: contains_string,
    MatcherType.EQUAL_TO_IGNORE_CASE: equal_to_ignoring_case,
    MatcherType.EQUAL_TO_IGNORE_WHITESPACE: equal_to_ignoring_whitespace,
}
_TEXT_MATCHER_TYPES = {*_TEXT_MATCHERS, MatcherType.CONTAINS_STRING_IN_ORDER}


class TextComparer(Matcher):
    """Compare the field, cast to ``str``, with text."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType, match_values: object) -> None:
        """Bind the matcher to a field, one of the text comparisons and the text.

        ``match_values`` is one value, or a list, tuple, set or frozenset of
        values. Every value is cast to ``str``, and ``match_values`` holds the
        result.

        - CONTAINS_STRING_IN_ORDER: the field must contain every value, in the
          order given, each one after the end of the one before. A set has no
          order and raises TypeError.
        - The other comparisons: any one of the values may match.

        Raises ValueError when ``match_values`` is an empty string or an empty
        collection.
        """
        super().__init__(match_col_key)
        _reject_unsupported(matcher_type, _TEXT_MATCHER_TYPES)
        self.matcher_type = matcher_type
        _reject_empty(match_values, matcher_type.value)

        choices = _choices(match_values)
        texts: tuple[str, ...] | frozenset[str]
        if choices is None:
            self.match_values = str(match_values)
            texts = (self.match_values,)
        else:
            as_text = (str(choice) for choice in choices)
            texts = frozenset(as_text) if isinstance(choices, frozenset) else tuple(as_text)
            self.match_values = texts

        self.my_matcher: HamcrestMatcher[Any]
        if matcher_type == MatcherType.CONTAINS_STRING_IN_ORDER:
            if isinstance(texts, frozenset):
                msg = 'CONTAINS_STRING_IN_ORDER needs an ordered list or tuple, not a set'
                raise TypeError(msg)
            self.my_matcher = _ContainsInOrder(texts)
        else:
            self.my_matcher = any_of(*(_TEXT_MATCHERS[matcher_type](text) for text in texts))

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        return [repr(self.match_col_key), str(self.matcher_type), repr(self.match_values)]

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field's text matches."""
        if not self.validate_key_exists(data_record):
            return False
        return match_equality(self.my_matcher) == str(data_record[self.match_col_key])


_NUMBER_MATCHERS: dict[MatcherType, Callable[..., HamcrestMatcher[Any]]] = {
    MatcherType.GREATER_THAN: greater_than,
    MatcherType.GREATER_THAN_EQUAL_TO: greater_than_or_equal_to,
    MatcherType.LESS_THAN: less_than,
    MatcherType.LESS_THAN_EQUAL_TO: less_than_or_equal_to,
    MatcherType.CLOSE_TO: close_to,
}


class NumberComparer(Matcher):
    """Compare the field with a number."""

    def __init__(
        self,
        match_col_key: Hashable,
        matcher_type: MatcherType,
        match_values: object,
        convert_none_to: object = None,
    ) -> None:
        """Bind the matcher to a field, one of the number comparisons and the number.

        ``match_values`` is a number, or a one-item list or tuple that holds
        it. The ordering comparisons also take other things that can be
        ordered against the field, a date for example, but not text, None or
        a collection. For CLOSE_TO it is a ``(number, delta)`` pair, as a list or tuple,
        or a one-item list or tuple that holds that pair.

        A field that holds None is compared as ``convert_none_to`` when that is given.

        Raises ValueError for an empty value or the wrong number of values,
        and TypeError for a value that is not a number: text, None or a
        collection, and for CLOSE_TO anything but a pair of real numbers.
        """
        super().__init__(match_col_key)
        _reject_unsupported(matcher_type, _NUMBER_MATCHERS)
        self.matcher_type = matcher_type
        self.convert_none = convert_none_to is not None
        self.replacement_val = convert_none_to
        _reject_empty(match_values, 'NumberComparer')

        self.my_matcher: HamcrestMatcher[Any]
        if matcher_type == MatcherType.CLOSE_TO:
            number, delta = self._number_and_delta(match_values)
            self.match_values = (number, delta)
            self.my_matcher = close_to(number, delta)
        else:
            self.match_values = self._one_number(match_values)
            self.my_matcher = _NUMBER_MATCHERS[matcher_type](self.match_values)

    @staticmethod
    def _one_number(match_values: object) -> object:
        """Return the number, unwrapped from a one-item list or tuple."""
        if isinstance(match_values, list | tuple):
            if len(match_values) != 1:
                msg = f'NumberComparer compares with one number, not {len(match_values)}'
                raise ValueError(msg)
            match_values = match_values[0]
        if match_values is None or isinstance(match_values, str | bytes | Collection):
            msg = f'NumberComparer compares with a number, got {match_values!r}'
            raise TypeError(msg)
        return match_values

    @staticmethod
    def _number_and_delta(match_values: object) -> tuple[Any, Any]:
        """Return the (number, delta) pair, unwrapped from a one-item list or tuple."""
        if isinstance(match_values, list | tuple) and len(match_values) == 1 and isinstance(match_values[0], list | tuple):
            match_values = match_values[0]
        if not isinstance(match_values, list | tuple):
            msg = 'CLOSE_TO needs a (number, delta) pair'
            raise TypeError(msg)
        if len(match_values) != _PAIR:
            msg = f'CLOSE_TO needs a (number, delta) pair, not {len(match_values)} values'
            raise ValueError(msg)
        for value in match_values:
            # Decimal and Fraction are fine; str, None and complex are not
            if isinstance(value, str | bytes) or not isinstance(value, SupportsFloat):
                msg = f'CLOSE_TO needs a (number, delta) pair of real numbers, got {value!r}'
                raise TypeError(msg)
        return (match_values[0], match_values[1])

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        args = [repr(self.match_col_key), str(self.matcher_type), repr(self.match_values)]
        if self.convert_none:
            args.append(f'convert_none_to={self.replacement_val!r}')
        return args

    def _identity(self) -> tuple[object, ...]:
        """Return what two matchers of one class must share to be equal."""
        return (*super()._identity(), self.replacement_val)

    def get_record_value(self, data_record: DataRecord) -> object:
        """Return the field's value, or the replacement value when it is None and one was set."""
        if self.convert_none and data_record[self.match_col_key] is None:
            return self.replacement_val
        return data_record[self.match_col_key]

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field compares true with the number."""
        if not self.validate_key_exists(data_record):
            return False
        return match_equality(self.my_matcher) == self.get_record_value(data_record)


def _is_empty() -> list[HamcrestMatcher[Any]]:
    """Return matchers for the empty string, list, dict and tuple."""
    return [equal_to(''), equal_to([]), equal_to({}), equal_to(())]


_EXISTS_MATCHERS: dict[MatcherType, Callable[[], HamcrestMatcher[Any]]] = {
    MatcherType.NONE: none,
    MatcherType.NOT_NONE: not_none,
    MatcherType.NONE_OR_EMPTY: lambda: any_of(none(), *_is_empty()),
    MatcherType.NOT_NONE_OR_EMPTY: lambda: all_of(not_none(), *(is_not(empty) for empty in _is_empty())),
}


class ExistsMatchers(Matcher):
    """Check whether the field is None, or None or empty, or the reverse."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType) -> None:
        """Bind the matcher to a field and pick one of the existence checks."""
        super().__init__(match_col_key)
        _reject_unsupported(matcher_type, _EXISTS_MATCHERS)
        self.matcher_type = matcher_type
        self.my_matcher: HamcrestMatcher[Any] = _EXISTS_MATCHERS[matcher_type]()

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        return [repr(self.match_col_key), str(self.matcher_type)]

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field passes the existence check."""
        if not self.validate_key_exists(data_record):
            return False
        return match_equality(self.my_matcher) == data_record[self.match_col_key]


_DICT_MATCHER_TYPES = {MatcherType.HAS_ENTRY, MatcherType.HAS_ENTRIES}


class DictMatchers(Matcher):
    """Check a field that holds a dict, or a list of dicts, for entries."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType, *match_values: object) -> None:
        """Bind the matcher to a field, to HAS_ENTRY or HAS_ENTRIES, and to the entries.

        ``match_values`` takes one of these forms:

        - A key and a value. HAS_ENTRIES also takes several key, value pairs,
          all of which must be present in the same dict. A key or a value may
          be a PyHamcrest matcher.
        - One or more dicts, of which any one may match. A dict matches when
          all its entries are present. With HAS_ENTRY each dict holds one entry.
        - One list of dicts: the same as passing those dicts.

        The field may be a dict, or a list of dicts of which any one may match.
        A field that is missing, None or empty never matches.

        Raises ValueError for no values, an odd number of key and value
        arguments, an empty dict, or more than one entry with HAS_ENTRY.
        Raises TypeError when dicts are mixed with other values, and for a
        key that no dict can hold, such as a list.
        """
        super().__init__(match_col_key)
        _reject_unsupported(matcher_type, _DICT_MATCHER_TYPES)
        self.matcher_type = matcher_type
        self._as_pairs = False

        if not match_values:
            msg = 'DictMatchers needs at least one match value'
            raise ValueError(msg)

        first = match_values[0]
        if isinstance(first, list):
            if len(match_values) != 1:
                msg = 'A list of dicts must be the only match value'
                raise ValueError(msg)
            self._entry_sets = self._from_dicts(tuple(first))
        elif isinstance(first, Mapping):
            self._entry_sets = self._from_dicts(match_values)
        else:
            self._as_pairs = True
            self._entry_sets = (self._from_pairs(match_values),)
        self.match_values = self._entry_sets

        self.my_matcher: HamcrestMatcher[Any] = any_of(
            # Only a dict has entries: a list also answers `0 in it` and `it[0]`
            *(
                all_of(instance_of(Mapping), *(self._entry_matcher(key, value) for key, value in entries))
                for entries in self._entry_sets
            )
        )

    @staticmethod
    def _entry_matcher(key: object, value: object) -> HamcrestMatcher[Any]:
        """Return a matcher for one entry. Raises TypeError for a key no dict can hold."""
        if isinstance(key, HamcrestMatcher):
            # Has to try the key matcher on every key of the dict
            return has_entry(key, value)
        if not isinstance(key, Hashable):
            msg = f'A dict cannot hold the key {key!r}'
            raise TypeError(msg)
        # Looks the key up, as a dict does
        return has_entries({key: value})

    def _check_entry_count(self, count: int) -> None:
        """Raise ValueError when HAS_ENTRY is given more than one entry."""
        if self.matcher_type == MatcherType.HAS_ENTRY and count != 1:
            msg = f'HAS_ENTRY takes one key and one value, not {count} entries. Use HAS_ENTRIES.'
            raise ValueError(msg)

    def _from_pairs(self, match_values: tuple[object, ...]) -> _Entries:
        """Return the entries given as key, value, key, value, ..."""
        if len(match_values) % _PAIR:
            msg = f'Match values must come in key, value pairs; got {len(match_values)} values'
            raise ValueError(msg)
        self._check_entry_count(len(match_values) // _PAIR)
        return tuple(zip(match_values[::2], match_values[1::2], strict=True))

    def _from_dicts(self, dicts: tuple[object, ...]) -> tuple[_Entries, ...]:
        """Return the entries of each dict."""
        if not dicts:
            msg = 'DictMatchers needs at least one dict to match'
            raise ValueError(msg)
        entry_sets: list[_Entries] = []
        for a_dict in dicts:
            if not isinstance(a_dict, Mapping):
                msg = f'Expected a dict of entries to match, got {a_dict!r}'
                raise TypeError(msg)
            if not a_dict:
                msg = 'An empty dict has no entries to match'
                raise ValueError(msg)
            self._check_entry_count(len(a_dict))
            entry_sets.append(tuple(a_dict.items()))
        return tuple(entry_sets)

    def _identity(self) -> tuple[object, ...]:
        """Return what two matchers of one class must share to be equal.

        Entries are compared as dicts, so their order does not count. Entries
        with a key given twice cannot be a dict and are compared in order.
        """
        return (self.matcher_type, self.match_col_key, [self._unordered(entries) for entries in self._entry_sets])

    @staticmethod
    def _unordered(entries: _Entries) -> object:
        """Return the entries as a dict, or as they are when a dict cannot hold them."""
        try:
            as_dict = dict(entries)
        except TypeError:
            # A PyHamcrest matcher used as a key need not be hashable
            return entries
        return as_dict if len(as_dict) == len(entries) else entries

    def _repr_args(self) -> list[str]:
        """Return the constructor arguments, as source text, for ``__repr__``."""
        if self._as_pairs:
            # A dict could not show a key that was given twice
            values = [repr(item) for entry in self._entry_sets[0] for item in entry]
        else:
            values = [repr(dict(entries)) for entries in self._entry_sets]
        return [repr(self.match_col_key), str(self.matcher_type), *values]

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field holds the entries."""
        if not self.validate_key_exists(data_record):
            return False

        field = data_record[self.match_col_key]
        if not field:
            # A field that is None or empty never matches
            return False
        if isinstance(field, list):
            return match_equality(has_item(self.my_matcher)) == field
        return match_equality(self.my_matcher) == field


class _FilterGroup(DataFilter, ABC):
    """Shared parts of the filters that combine several filters."""

    def __init__(self, *filters: DataFilter) -> None:
        """Combine ``filters``. Raises ValueError for none, TypeError for a non-filter."""
        if not filters:
            msg = f'{self.__class__.__name__} needs at least one filter'
            raise ValueError(msg)
        for a_filter in filters:
            _require_filter(a_filter)
        self.filters = filters

    def __repr__(self) -> str:
        """Return the call that builds this filter."""
        return f'{self.__class__.__name__}({", ".join(repr(a_filter) for a_filter in self.filters)})'

    def __eq__(self, other: object) -> bool:
        """Compare class and filters, in order."""
        if isinstance(other, _FilterGroup) and other.__class__ is self.__class__:
            return self.filters == other.filters
        return NotImplemented

    def __hash__(self) -> int:
        """Hash on class and filters, in line with ``__eq__``."""
        return hash((self.__class__, self.filters))


class AnyOf(_FilterGroup):
    """Match a record that at least one of the filters matches."""

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether any filter matches ``data_record``."""
        return any(a_filter.is_match(data_record) for a_filter in self.filters)


class AllOf(_FilterGroup):
    """Match a record that every one of the filters matches."""

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether every filter matches ``data_record``."""
        return all(a_filter.is_match(data_record) for a_filter in self.filters)


class Not(DataFilter):
    """Match a record that the filter does not match.

    A matcher other than ``AnythingMatcher`` never matches a record that lacks
    its field, so ``Not`` of it does match such a record.
    """

    def __init__(self, data_filter: DataFilter) -> None:
        """Negate ``data_filter``. Raises TypeError for a non-filter."""
        _require_filter(data_filter)
        self.data_filter = data_filter

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the filter does not match ``data_record``."""
        return not self.data_filter.is_match(data_record)

    def __repr__(self) -> str:
        """Return the call that builds this filter."""
        return f'Not({self.data_filter!r})'

    def __eq__(self, other: object) -> bool:
        """Compare the negated filters."""
        if isinstance(other, Not):
            return self.data_filter == other.data_filter
        return NotImplemented

    def __hash__(self) -> int:
        """Hash on the negated filter, in line with ``__eq__``."""
        return hash((Not, self.data_filter))
