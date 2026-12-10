"""Data filters built on PyHamcrest matchers.

Each matcher is bound to one field of a data record (the "match key") and
answers a single question: does that field of this record match these values?
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Hashable, Mapping, Sized
from enum import Enum
from typing import Any

from hamcrest import (
    all_of,
    any_of,
    anything,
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
    is_not,
    less_than,
    less_than_or_equal_to,
    match_equality,
    none,
    not_none,
    starts_with,
    string_contains_in_order,
)

# A data record. Most matchers look their field up in it by key.
type DataRecord = Mapping[Any, Any]

# A HAS_ENTRY match takes one key and one value.
_HAS_ENTRY_VALUE_COUNT = 2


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


def pull_val[T](x: T) -> T:
    """Return the single value unpacked from a one-item list with ``*``."""
    return x


class Matcher(ABC):
    """Base class of every matcher: one comparison on one field of a record."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        self.matcher_type = MatcherType.NOTHING
        self.match_col_key = match_col_key
        self.my_logger = logging.getLogger('matching')

    @abstractmethod
    def is_match(self, match_values: Any, data_record: Any) -> bool:  # noqa: ANN401
        """Return whether the field of ``data_record`` matches ``match_values``."""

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
        """Generate a value suitable for hashing, dictionary key."""
        return frozenset((self.matcher_type.value, self.match_col_key))

    def __repr__(self) -> str:
        """Return the class name, matcher type and match key."""
        return f'{self.__class__.__name__}({self.matcher_type!r}, {self.match_col_key!r})'

    def __str__(self) -> str:
        """Describe the matcher in a sentence."""
        return f'Matcher for {self.matcher_type.value!r} matching on field {self.match_col_key!r}'

    def __eq__(self, other: object) -> bool:
        """Matchers are equal when class, matcher type and match key agree."""
        if isinstance(other, Matcher) and other.__class__ is self.__class__:
            return (self.matcher_type, self.match_col_key) == (other.matcher_type, other.match_col_key)
        return NotImplemented

    def __hash__(self) -> int:
        """Hash on class, matcher type and match key, in line with ``__eq__``."""
        return hash((self.__class__, self.matcher_type, self.match_col_key))


class NothingMatcher(Matcher):
    """Matcher never successfully matches any input. Always returns False."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key
        self.matcher_type = MatcherType.NOTHING

    def is_match(self, match_values: object, data_record: object) -> bool:  # noqa: ARG002
        """Return False, whatever the arguments."""
        self.my_logger.info('No Matcher set, defaults to Nothing Matcher. Always False.')
        return False


class AnythingMatcher(Matcher):
    """Matcher always successfully matches any input. Always returns True."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key
        self.matcher_type = MatcherType.ANYTHING
        self.my_matcher = anything(f'Anything for {match_col_key}')

    def is_match(self, match_values: object, data_record: object) -> bool:  # noqa: ARG002
        """Return True, whatever the record."""
        return match_equality(self.my_matcher) == data_record


class EqualTo(Matcher):
    """Equal To matching style. Values are compared as they are, with no casting."""

    def __init__(self, match_col_key: Hashable) -> None:
        """Bind the matcher to the record field named ``match_col_key``."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key
        self.matcher_type = MatcherType.EQUAL_TO

    def is_match(self, match_values: Sized, data_record: DataRecord) -> bool:
        """Return whether the field equals ``match_values``.

        ``match_values`` must have a length: a string, a list, a tuple and so
        on. Wrap a number or a bool in a list.

        - A list of values: the field may equal any one of them. When the
          field itself holds a list, any item of it may equal any one of them.
        - Anything else: the field must equal it as a whole.

        Raises NotImplementedError when ``match_values`` is empty.
        """
        if not self.validate_key_exists(data_record):
            return False

        if len(match_values) == 0:
            self.my_logger.warning('No Match Values provided, raising Error')
            msg = 'Cannot use Equal To to check for empty string. Use None or Not_None.'
            raise NotImplementedError(msg)

        if isinstance(match_values, list):
            if len(match_values) == 1 and not isinstance(data_record[self.match_col_key], list):
                q_match_values = pull_val(*match_values)
                return match_equality(equal_to(q_match_values)) == data_record[self.match_col_key]

            # has_item will iterate a sequence ...
            if isinstance(data_record[self.match_col_key], list):
                check_list = [
                    match_equality(has_item(equal_to(dr))) == list(match_values) for dr in data_record[self.match_col_key]
                ]
                return any(check_list)
            return match_equality(has_item(equal_to(data_record[self.match_col_key]))) == list(match_values)
        return match_equality(equal_to(match_values)) == data_record[self.match_col_key]


class TextComparer(Matcher):
    """Compare the field, cast to ``str``, with text."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType) -> None:
        """Bind the matcher to a field and pick one of the text comparisons."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key

        if matcher_type == MatcherType.STARTS_WITH:
            self.matcher_type = MatcherType.STARTS_WITH
            self.my_matcher = starts_with

        elif matcher_type == MatcherType.CONTAINS_STRING:
            self.matcher_type = MatcherType.CONTAINS_STRING
            self.my_matcher = contains_string

        elif matcher_type == MatcherType.CONTAINS_STRING_IN_ORDER:
            self.matcher_type = MatcherType.CONTAINS_STRING_IN_ORDER
            self.my_matcher = string_contains_in_order

        elif matcher_type == MatcherType.EQUAL_TO_IGNORE_CASE:
            self.matcher_type = MatcherType.EQUAL_TO_IGNORE_CASE
            self.my_matcher = equal_to_ignoring_case

        elif matcher_type == MatcherType.EQUAL_TO_IGNORE_WHITESPACE:
            self.matcher_type = MatcherType.EQUAL_TO_IGNORE_WHITESPACE
            self.my_matcher = equal_to_ignoring_whitespace

        else:
            msg = f'Matcher for {matcher_type} not implemented'
            raise NotImplementedError(msg)

    def is_match(self, match_values: str | list[str], data_record: DataRecord) -> bool:
        """Return whether the field's text matches the value, or any one of a list of values."""
        if not self.validate_key_exists(data_record):
            return False

        if len(match_values) == 0:
            self.my_logger.warning('No Match Values provided, raising Error')
            msg = f'Cannot use {self.matcher_type.value} to check for empty string. Use None or Not_None.'
            raise NotImplementedError(msg)

        if isinstance(match_values, list):
            if len(match_values) == 1:
                q_match_values = pull_val(*match_values)
                return match_equality(self.my_matcher(q_match_values)) == str(data_record[self.match_col_key])
            matches_list = [
                q for q in match_values if match_equality(self.my_matcher(q)) == str(data_record[self.match_col_key])
            ]
            return len(matches_list) > 0
        return match_equality(self.my_matcher(match_values)) == str(data_record[self.match_col_key])


class NumberComparer(Matcher):
    """Compare the field with a number."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType, convert_none_to: object = None) -> None:
        """Bind the matcher to a field and pick one of the number comparisons.

        A field that holds None is compared as ``convert_none_to`` when that is given.
        """
        super().__init__(match_col_key)
        self.match_col_key = match_col_key
        self.replacement_val = None
        self.my_matcher: Callable[..., Any]
        if convert_none_to is None:
            self.convert_none = False
        else:
            self.convert_none = True
            self.replacement_val = convert_none_to

        if matcher_type == MatcherType.GREATER_THAN:
            self.matcher_type = MatcherType.GREATER_THAN
            self.my_matcher = greater_than

        elif matcher_type == MatcherType.GREATER_THAN_EQUAL_TO:
            self.matcher_type = MatcherType.GREATER_THAN_EQUAL_TO
            self.my_matcher = greater_than_or_equal_to

        elif matcher_type == MatcherType.LESS_THAN:
            self.matcher_type = MatcherType.LESS_THAN
            self.my_matcher = less_than

        elif matcher_type == MatcherType.LESS_THAN_EQUAL_TO:
            self.matcher_type = MatcherType.LESS_THAN_EQUAL_TO
            self.my_matcher = less_than_or_equal_to

        elif matcher_type == MatcherType.CLOSE_TO:
            self.matcher_type = MatcherType.CLOSE_TO
            self.my_matcher = close_to
        else:
            msg = f'Matcher for {matcher_type} not implemented'
            raise NotImplementedError(msg)

    def get_record_value(self, data_record: DataRecord) -> object:
        """Return the field's value, or the replacement value when it is None and one was set."""
        if self.convert_none and data_record[self.match_col_key] is None:
            return_val = self.replacement_val
        else:
            return_val = data_record[self.match_col_key]
        return return_val

    def is_match(self, match_values: Any, data_record: DataRecord) -> bool:  # noqa: ANN401
        """Return whether the field compares true with the number.

        ``match_values`` is a number or a one-item list that holds it. For
        CLOSE_TO it is a ``(number, delta)`` tuple, or a one-item list that
        holds that tuple.

        Raises NotImplementedError for an empty list or a list of several items.
        """
        if not self.validate_key_exists(data_record):
            return False

        if isinstance(match_values, list):
            if len(match_values) == 0:
                self.my_logger.warning('No Match Values provided, raising Error')
                cls_name = self.__class__.__name__
                msg = f'Cannot use {cls_name} to check for empty string. Use None or Not_None.'
                raise NotImplementedError(msg)
            if len(match_values) == 1:
                q_match_values = pull_val(*match_values)
                test_val = self.get_record_value(data_record)
                if self.matcher_type == MatcherType.CLOSE_TO:
                    # The one item is the (number, delta) tuple
                    return match_equality(self.my_matcher(*q_match_values)) == test_val
                return match_equality(self.my_matcher(q_match_values)) == test_val
            cls_name = self.__class__.__name__
            msg = f'Cannot use {cls_name} to check  a list of values'
            raise NotImplementedError(msg)

        if self.matcher_type == MatcherType.CLOSE_TO:
            # Expect a tuple for Close To for Num, Delta...so unpack values
            test_val = self.get_record_value(data_record)
            return match_equality(self.my_matcher(*match_values)) == test_val
        test_val = self.get_record_value(data_record)
        return match_equality(self.my_matcher(match_values)) == test_val


class ExistsMatchers(Matcher):
    """Check whether the field is None, or None or empty, or the reverse."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType) -> None:
        """Bind the matcher to a field and pick one of the existence checks."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key

        if matcher_type in (MatcherType.NONE, MatcherType.NONE_OR_EMPTY):
            self.matcher_type = MatcherType(matcher_type)
            self.my_matcher = none

        elif matcher_type in (MatcherType.NOT_NONE, MatcherType.NOT_NONE_OR_EMPTY):
            self.matcher_type = MatcherType(matcher_type)
            self.my_matcher = not_none

        else:
            msg = f'Matcher for {matcher_type} not implemented'
            raise NotImplementedError(msg)

    def is_match(self, data_record: DataRecord) -> bool:
        """Return whether the field passes the existence check. Takes no match values."""
        if not self.validate_key_exists(data_record):
            return False

        if self.matcher_type in (MatcherType.NONE, MatcherType.NOT_NONE):
            return match_equality(self.my_matcher()) == data_record[self.match_col_key]

        # Special case of chaining equal to with none
        if self.matcher_type == MatcherType.NONE_OR_EMPTY:
            return (
                match_equality(any_of(self.my_matcher(), equal_to(''), equal_to([]), equal_to({}), equal_to(())))
                == data_record[self.match_col_key]
            )

        if self.matcher_type == MatcherType.NOT_NONE_OR_EMPTY:
            return (
                match_equality(
                    all_of(
                        self.my_matcher(),
                        is_not(equal_to('')),
                        is_not(equal_to([])),
                        is_not(equal_to({})),
                        is_not(equal_to(())),
                    )
                )
                == data_record[self.match_col_key]
            )
        msg = f'Matcher for {self.matcher_type} not implemented'
        raise NotImplementedError(msg)


class DictMatchers(Matcher):
    """Check a field that holds a dict, or a list of dicts, for entries."""

    def __init__(self, match_col_key: Hashable, matcher_type: MatcherType) -> None:
        """Bind the matcher to a field and pick HAS_ENTRY or HAS_ENTRIES."""
        super().__init__(match_col_key)
        self.match_col_key = match_col_key

        if matcher_type == MatcherType.HAS_ENTRY:
            self.matcher_type = MatcherType(matcher_type)
            self.my_matcher = has_entry

        elif matcher_type == MatcherType.HAS_ENTRIES:
            self.matcher_type = MatcherType(matcher_type)
            self.my_matcher = has_entries

        else:
            msg = f'Matcher for {matcher_type} not implemented'
            raise NotImplementedError(msg)

    def is_match(self, *match_values: Any, data_record: DataRecord) -> bool:  # noqa: ANN401, C901, PLR0911
        """Return whether the field holds the entries.

        ``data_record`` is keyword-only. At least one match value is required.
        A field that is missing, None or empty never matches. ``match_values``
        takes one of these forms:

        - A key and a value. HAS_ENTRIES also takes several key, value pairs,
          all of which must be present. The field may be a dict, or a list of
          dicts of which any one may match.
        - One list of dicts, of which any one may match. The field may be a
          dict or a list of dicts.
        - One or more dicts, of which any one may match. The field must be a
          dict.

        With HAS_ENTRY, more than two match values raise ValueError once the
        field is found and not empty, and a dict matched against a dict field
        must hold a single entry.
        """
        if not self.validate_key_exists(data_record):
            return False

        if not data_record[self.match_col_key]:
            # If record is None or empty, no match
            return False

        if self.matcher_type == MatcherType.HAS_ENTRY and len(match_values) > _HAS_ENTRY_VALUE_COUNT:
            msg = 'HAS_ENTRY matcher only accepts two values'
            raise ValueError(msg)

        if isinstance(match_values[0], list) and isinstance(data_record[self.match_col_key], list):
            # Two lists...
            check_list = []
            for m_dict in match_values[0]:
                # Unpack list of dictionaries to list of tuples to list of match_values
                mv = [item for tup in m_dict.items() for item in tup]
                check_list.append(match_equality(has_item(has_entries(*mv))) == list(data_record[self.match_col_key]))
            return any(check_list)

        if isinstance(match_values[0], list) and isinstance(data_record[self.match_col_key], dict):
            # A list of dicts against one dict
            check_list = []
            for m_dict in match_values[0]:
                # Unpack list of dictionaries to list of tuples to list of match_values
                mv = [item for tup in m_dict.items() for item in tup]
                check_list.append(match_equality(self.my_matcher(*mv)) == data_record[self.match_col_key])
            return any(check_list)

        if isinstance(data_record[self.match_col_key], list):
            # has_item will iterate a sequence ...
            # One has_entry per key, value pair, all against the same dict. has_entry
            # keeps a matcher given as the key working, which has_entries does not.
            if len(match_values) % 2:
                msg = 'A field that holds a list needs match values in key, value pairs'
                raise TypeError(msg)
            pairs = zip(match_values[::2], match_values[1::2], strict=True)
            every_pair = all_of(*(has_entry(key, value) for key, value in pairs))
            return match_equality(has_item(every_pair)) == list(data_record[self.match_col_key])

        if isinstance(match_values[0], dict):
            check_list = []
            for m_dict in match_values:
                # Unpack list of dictionaries to list of tuples to list of match_values
                mv = [item for tup in m_dict.items() for item in tup]
                check_list.append(match_equality(self.my_matcher(*mv)) == data_record[self.match_col_key])
            return any(check_list)

        return match_equality(self.my_matcher(*match_values)) == data_record[self.match_col_key]
