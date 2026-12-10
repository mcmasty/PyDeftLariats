from collections import UserList
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Any
from unittest import TestCase

from hamcrest import *
from hamcrest.core.base_matcher import BaseMatcher

import deftlariat
from deftlariat import (
    AllOf,
    AnyOf,
    AnythingMatcher,
    DataFilter,
    DictMatchers,
    EqualTo,
    ExistsMatchers,
    Matcher,
    MatcherType,
    Not,
    NothingMatcher,
    NumberComparer,
    TextComparer,
)

TEXT_MATCHER_TYPES = [
    MatcherType.STARTS_WITH,
    MatcherType.CONTAINS_STRING,
    MatcherType.CONTAINS_STRING_IN_ORDER,
    MatcherType.EQUAL_TO_IGNORE_WHITESPACE,
    MatcherType.EQUAL_TO_IGNORE_CASE,
]

ORDERING_MATCHER_TYPES = [
    MatcherType.GREATER_THAN,
    MatcherType.GREATER_THAN_EQUAL_TO,
    MatcherType.LESS_THAN,
    MatcherType.LESS_THAN_EQUAL_TO,
]


class TestAnythingMatcher(TestCase):
    def test_record_is_match(self):
        a_matcher = AnythingMatcher('full_record')

        for record in ({}, object(), None, 1, 'cat'):
            assert_that(a_matcher.is_match(record), equal_to(True))


class TestNothingMatcher(TestCase):
    def test_never_matches(self):
        matcher = NothingMatcher('name')

        self.assertFalse(matcher.is_match({'name': 'Scarlet Shelton'}))
        self.assertFalse(matcher.is_match(None))


class TestEqualTo(TestCase):
    def test_is_match_single(self):
        test_data_record = {'name': 'Scarlet Shelton'}

        assert_that(EqualTo('name', 'Scarlet Shelton').is_match(test_data_record), equal_to(True))
        assert_that(EqualTo('name', 'Bob Fisher').is_match(test_data_record), equal_to(False))

    def test_empty_values_raise_error(self):
        for empty in ([], (), set(), '', {}):
            with self.subTest(empty=empty), self.assertRaises(ValueError):
                EqualTo('name', empty)

    def test_is_match_list(self):
        test_data_record = {'name': 'Scarlet Shelton'}

        self.assertTrue(EqualTo('name', ['Scarlet Shelton']).is_match(test_data_record), 'single item list')
        self.assertTrue(
            EqualTo('name', ['Rudy Stout', 'Todd Lee', 'Scarlet Shelton']).is_match(test_data_record),
            'one of many people',
        )
        self.assertFalse(EqualTo('name', ['Rudy Stout', 'Todd Lee']).is_match(test_data_record), 'not in the list')

    def test_tuple_and_set_mean_any_of_like_a_list(self):
        record = {'number': 5}

        for values in ([4, 5], (4, 5), {4, 5}, frozenset({4, 5})):
            with self.subTest(values=values):
                self.assertTrue(EqualTo('number', values).is_match(record))
        for values in ([4, 6], (4, 6), {4, 6}, frozenset({4, 6})):
            with self.subTest(values=values):
                self.assertFalse(EqualTo('number', values).is_match(record))

    def test_scalar_values_need_no_list(self):
        self.assertTrue(EqualTo('number', 5).is_match({'number': 5}))
        self.assertFalse(EqualTo('number', 5).is_match({'number': 6}))
        self.assertTrue(EqualTo('flag', True).is_match({'flag': True}))
        self.assertTrue(EqualTo('gone', None).is_match({'gone': None}))
        self.assertTrue(EqualTo('config', {'a': 1}).is_match({'config': {'a': 1}}))

    def test_single_value_is_compared_whole_with_a_list_field(self):
        record = {'tags': ['a', 'b']}

        self.assertFalse(EqualTo('tags', 'a').is_match(record), 'A single value is not looked up in the list')
        self.assertTrue(EqualTo('tags', ['a']).is_match(record), 'A list of choices is')
        self.assertTrue(EqualTo('tags', ['z', 'b']).is_match(record))
        self.assertFalse(EqualTo('tags', ['y', 'z']).is_match(record))

    def test_list_field_may_equal_a_choice_as_a_whole(self):
        record = {'tags': ['a', 'b']}

        self.assertTrue(EqualTo('tags', [['a', 'b'], ['c', 'd']]).is_match(record))
        self.assertTrue(EqualTo('tags', [UserList(['a', 'b'])]).is_match(record), 'Anything equal to the list counts')
        self.assertFalse(EqualTo('tags', ['ab', ('a', 'b')]).is_match(record))
        self.assertFalse(EqualTo('tags', [['a'], ['c', 'd']]).is_match(record))

    def test_is_key_not_in_data(self):
        self.assertFalse(EqualTo('name', ['Scarlet Shelton']).is_match({'full_name': 'Scarlet Shelton'}))

    def test_boolean(self):
        test_data_record = {'full_name': True}

        self.assertFalse(EqualTo('full_name', [False]).is_match(test_data_record), 'Check boolean no match')
        self.assertTrue(EqualTo('full_name', [True]).is_match(test_data_record), 'Check boolean does match')

    def test_obj(self):
        class MyObject:
            def __init__(self, something):
                self.foo = something

            def __eq__(self, other):
                return self.foo == other.foo

            def __hash__(self):
                return hash(self.foo)

        test_data_record = {'full_name': [MyObject('cad')]}

        self.assertFalse(EqualTo('full_name', [MyObject(None)]).is_match(test_data_record))
        self.assertTrue(
            EqualTo('full_name', [MyObject('cad'), MyObject('aaa')]).is_match(test_data_record),
            'One of the objects is equal',
        )

    def test_later_change_to_the_callers_list_is_ignored(self):
        choices = [1]
        matcher = EqualTo('number', choices)
        choices.append(5)

        self.assertFalse(matcher.is_match({'number': 5}))
        self.assertEqual(matcher.match_values, (1,))


class TestTextCompareBoundaryCases(TestCase):
    def test_empty_values_raise_error(self):
        for m_type in TEXT_MATCHER_TYPES:
            for empty in ([], '', ()):
                with self.subTest(m_type=m_type, empty=empty), self.assertRaises(ValueError):
                    TextComparer('text_col', m_type, empty)

    def test_key_not_in_data_record(self):
        for m_type in TEXT_MATCHER_TYPES:
            comparer = TextComparer('text_col', m_type, ['Super'])
            assert_that(
                comparer.is_match({'rating': 'Superduper'}),
                equal_to(False),
                'Col not present in data record returns FALSE',
            )

    def test_bad_matcher_type(self):
        with self.assertRaises(NotImplementedError):
            TextComparer('Foo', MatcherType.GREATER_THAN_EQUAL_TO, 'text')


class TestStartsWith(TestCase):
    def test_is_match_multiple_values(self):
        test_data_record = {'equipment': 'baseball'}

        def ball_starts_with(values):
            return TextComparer('equipment', MatcherType.STARTS_WITH, values).is_match(test_data_record)

        self.assertTrue(ball_starts_with(['base']), 'single item list')
        self.assertTrue(ball_starts_with(['foot', 'soccer', 'base']), 'find one of the balls')
        self.assertFalse(ball_starts_with(['foot', 'soccer', 'basket']), 'No balls to find')

    def test_tuple_and_set_mean_any_of_like_a_list(self):
        record = {'greeting': 'hello world'}

        for values in (['x', 'hell'], ('x', 'hell'), {'x', 'hell'}):
            with self.subTest(values=values):
                self.assertTrue(TextComparer('greeting', MatcherType.STARTS_WITH, values).is_match(record))

    def test_is_match_single_value(self):
        rating_starts_with = TextComparer('rating', MatcherType.STARTS_WITH, 'Super')

        self.assertTrue(rating_starts_with.is_match({'rating': 'Superduper'}))

    def test_is_match_convert_to_str(self):
        test_data_record = {'department': 11223344}

        def dept_starts_with(values):
            return TextComparer('department', MatcherType.STARTS_WITH, values).is_match(test_data_record)

        self.assertTrue(dept_starts_with('1122'), 'single item')
        self.assertTrue(dept_starts_with(['1122']), 'single item list')
        self.assertTrue(dept_starts_with(['2222', '1122', '3333']), 'multiple item list')
        self.assertFalse(dept_starts_with('122'), 'No-Match')

    def test_filters_that_match_different_text_are_not_equal(self):
        starts_with_true = TextComparer('flag', MatcherType.STARTS_WITH, True)
        starts_with_one = TextComparer('flag', MatcherType.STARTS_WITH, 1)

        self.assertTrue(starts_with_true.is_match({'flag': 'True'}))
        self.assertFalse(starts_with_one.is_match({'flag': 'True'}))
        self.assertNotEqual(starts_with_true, starts_with_one)
        self.assertEqual(starts_with_one, TextComparer('flag', MatcherType.STARTS_WITH, '1'))
        self.assertEqual(starts_with_one.match_values, '1')
        self.assertEqual(TextComparer('flag', MatcherType.STARTS_WITH, [1, 2]).match_values, ('1', '2'))

    def test_values_that_are_not_text_are_cast_to_str(self):
        record = {'department': 11223344}

        self.assertTrue(TextComparer('department', MatcherType.STARTS_WITH, 1122).is_match(record))
        self.assertTrue(TextComparer('department', MatcherType.STARTS_WITH, [1122]).is_match(record))
        self.assertFalse(TextComparer('department', MatcherType.STARTS_WITH, [99]).is_match(record))


class TestEqualToIgnoreCase(TestCase):
    def test_is_match_multiple_values(self):
        test_data_record = {'equipment': 'basEBAll'}

        def eq_ignore_case(values):
            return TextComparer('equipment', MatcherType.EQUAL_TO_IGNORE_CASE, values).is_match(test_data_record)

        self.assertTrue(eq_ignore_case(['baseball']), 'single item list')
        self.assertTrue(eq_ignore_case(['football', 'baseball']), 'find one of the balls')
        self.assertFalse(eq_ignore_case(['foot', 'soccer', 'basket']), 'No balls to find')

    def test_ignore_whitespace(self):
        for test_data_record in ({'department': 11223344}, {'department': '  11223344  '}):
            with self.subTest(record=test_data_record):

                def eq_ignore_whitespace(values, record=test_data_record):
                    return TextComparer('department', MatcherType.EQUAL_TO_IGNORE_WHITESPACE, values).is_match(record)

                self.assertTrue(eq_ignore_whitespace('11223344'), 'single item')
                self.assertTrue(eq_ignore_whitespace(['11223344']), 'single item list')
                self.assertTrue(eq_ignore_whitespace(['2222', '1122', '11223344']), 'multiple item list')
                self.assertFalse(eq_ignore_whitespace('122'), 'No-Match')


class TestContainsString(TestCase):
    def test_contains_string(self):
        record = {'dept': 'Brass Section'}

        def contains(values):
            return TextComparer('dept', MatcherType.CONTAINS_STRING, values).is_match(record)

        self.assertTrue(contains('ass Sec'))
        self.assertFalse(contains('Strings'))
        self.assertTrue(contains(['Strings', 'Brass']), 'Any one of a list may match')
        self.assertFalse(contains(['Strings', 'Reeds']))

    def test_contains_string_in_order(self):
        record = {'dept': 'Brass Section'}

        def in_order(values):
            return TextComparer('dept', MatcherType.CONTAINS_STRING_IN_ORDER, values).is_match(record)

        self.assertTrue(in_order('Section'))
        self.assertFalse(in_order('Strings'))
        self.assertTrue(in_order(['Brass', 'Section']), 'Both, in this order')
        self.assertTrue(in_order(('Br', 'ss', 'Sec')))
        self.assertFalse(in_order(['Section', 'Brass']), 'Both are there, in the other order')
        self.assertFalse(in_order(['Brass', 'Strings']), 'Every value must be there')

    def test_in_order_needs_one_occurrence_for_each_value(self):
        def in_order(values, text):
            return TextComparer('dept', MatcherType.CONTAINS_STRING_IN_ORDER, values).is_match({'dept': text})

        self.assertFalse(in_order(['id', 'id'], 'id'), 'One occurrence does not count twice')
        self.assertTrue(in_order(['id', 'id'], 'id-id'))
        self.assertFalse(in_order(['foobar', 'foo'], 'foobar'), 'The second must come after the end of the first')
        self.assertTrue(in_order(['foobar', 'foo'], 'foobarfoo'))
        self.assertFalse(in_order(['aba', 'ba'], 'aba'), 'Occurrences may not overlap')

    def test_in_order_matcher_describes_itself(self):
        matcher = TextComparer('dept', MatcherType.CONTAINS_STRING_IN_ORDER, ['Brass', 'Section'])

        self.assertEqual(str(matcher.my_matcher), "a string containing, in order, 'Brass', 'Section'")

    def test_in_order_rejects_a_set(self):
        with self.assertRaises(TypeError):
            TextComparer('dept', MatcherType.CONTAINS_STRING_IN_ORDER, {'Brass', 'Section'})


class TestNumberComparisons(TestCase):
    def check(self, convert_none_to, test_data_record):
        def compare(matcher_type, values):
            matcher = NumberComparer('my_number', matcher_type, values, convert_none_to=convert_none_to)
            return matcher.is_match(test_data_record)

        self.assertTrue(compare(MatcherType.GREATER_THAN, 4), ' 5 > 4 = True')
        self.assertTrue(compare(MatcherType.GREATER_THAN_EQUAL_TO, 4), ' 5 >= 4 = True ')
        self.assertFalse(compare(MatcherType.LESS_THAN, 4), ' 5 < 4 = False')
        self.assertFalse(compare(MatcherType.LESS_THAN_EQUAL_TO, 4), ' 5 <= 4 = False ')
        self.assertTrue(compare(MatcherType.CLOSE_TO, (4, 2)), ' 5 close to (4,2) = True')
        self.assertTrue(compare(MatcherType.CLOSE_TO, (4, 1)), ' 5 close to (4,1) = True')

        self.assertFalse(compare(MatcherType.GREATER_THAN, 10), ' 5 > 10 = False')
        self.assertFalse(compare(MatcherType.GREATER_THAN_EQUAL_TO, 10), ' 5 >= 10 False ')
        self.assertTrue(compare(MatcherType.LESS_THAN, 10), ' 5 < 10 = True')
        self.assertTrue(compare(MatcherType.LESS_THAN_EQUAL_TO, 10), ' 5 <= 10 = True ')
        self.assertFalse(compare(MatcherType.CLOSE_TO, (10, 2)), ' 5 close to (10,2) = False')
        self.assertFalse(compare(MatcherType.CLOSE_TO, (10, 1)), ' 5 close to (10,1) = False')

    def test_single_value(self):
        self.check(None, {'my_number': 5})

    def test_single_none_with_replacement(self):
        self.check(5, {'my_number': None})

    def test_replacement_of_zero_is_used(self):
        matcher = NumberComparer('my_number', MatcherType.LESS_THAN, 1, convert_none_to=0)

        self.assertTrue(matcher.is_match({'my_number': None}))

    def test_none_without_replacement_does_not_match(self):
        for m_type in ORDERING_MATCHER_TYPES:
            self.assertFalse(NumberComparer('my_number', m_type, 4).is_match({'my_number': None}))

    def test_one_item_list_or_tuple_holds_the_number(self):
        test_data_record = {'my_number': 5}

        self.assertTrue(NumberComparer('my_number', MatcherType.GREATER_THAN, [4]).is_match(test_data_record))
        self.assertFalse(NumberComparer('my_number', MatcherType.GREATER_THAN, [10]).is_match(test_data_record))
        self.assertTrue(NumberComparer('my_number', MatcherType.GREATER_THAN, (4,)).is_match(test_data_record))


class TestNumberMatcherBoundaryCases(TestCase):
    def test_empty_input(self):
        for m_type in [*ORDERING_MATCHER_TYPES, MatcherType.CLOSE_TO]:
            with self.subTest(m_type=m_type), self.assertRaises(ValueError):
                NumberComparer('number_col', m_type, [])

    def test_key_not_in_data_record(self):
        test_data_record = {'some_other_columns': 11223344}

        for m_type in ORDERING_MATCHER_TYPES:
            assert_that(NumberComparer('number_col', m_type, 5).is_match(test_data_record), equal_to(False))
        assert_that(NumberComparer('number_col', MatcherType.CLOSE_TO, (5, 1)).is_match(test_data_record), equal_to(False))

    def test_reject_multiple_inputs(self):
        for m_type in [*ORDERING_MATCHER_TYPES, MatcherType.CLOSE_TO]:
            with self.subTest(m_type=m_type), self.assertRaises(ValueError):
                NumberComparer('number_col', m_type, [1, 2, 3, 4])

    def test_empty_values_of_any_kind_are_rejected_when_built(self):
        for m_type in [*ORDERING_MATCHER_TYPES, MatcherType.CLOSE_TO]:
            for empty in ((), set(), {}, ''):
                with self.subTest(m_type=m_type, empty=empty), self.assertRaises(ValueError):
                    NumberComparer('number_col', m_type, empty)

    def test_values_that_are_not_numbers_are_rejected_when_built(self):
        for m_type in ORDERING_MATCHER_TYPES:
            for values in ('10', b'10', None, {1, 2}, {'a': 1}, [[4]], [None], ['10']):
                with self.subTest(m_type=m_type, values=values), self.assertRaises(TypeError):
                    NumberComparer('number_col', m_type, values)

    def test_other_ordered_values_are_accepted(self):
        record = {'number_col': date(2026, 6, 1)}

        self.assertTrue(NumberComparer('number_col', MatcherType.GREATER_THAN, date(2026, 1, 1)).is_match(record))
        self.assertTrue(NumberComparer('number_col', MatcherType.LESS_THAN, Decimal('2.5')).is_match({'number_col': 2}))

    def test_bad_matcher_type(self):
        with self.assertRaises(NotImplementedError):
            NumberComparer('Foo', MatcherType.STARTS_WITH, 5)


class TestCloseTo(TestCase):
    def test_pair_as_tuple_list_or_one_item_list(self):
        record = {'number': 5}

        for near in ((4, 2), [4, 2], [(4, 2)], ([4, 2],)):
            with self.subTest(values=near):
                self.assertTrue(NumberComparer('number', MatcherType.CLOSE_TO, near).is_match(record))
        for far in ((10, 2), [10, 2], [(10, 2)]):
            with self.subTest(values=far):
                self.assertFalse(NumberComparer('number', MatcherType.CLOSE_TO, far).is_match(record))

    def test_a_bare_number_is_rejected_when_built(self):
        with self.assertRaises(TypeError):
            NumberComparer('number', MatcherType.CLOSE_TO, 4)

    def test_values_that_are_not_real_numbers_are_rejected_when_built(self):
        for values in (('a', 'b'), ('4', 2), (4, None), (1j, 1), (4, b'2')):
            with self.subTest(values=values), self.assertRaises(TypeError):
                NumberComparer('number', MatcherType.CLOSE_TO, values)

    def test_decimal_and_fraction_are_numbers(self):
        for values in ((Decimal('4.5'), 1), (Fraction(9, 2), Fraction(1, 2)), (4.5, True)):
            with self.subTest(values=values):
                self.assertTrue(NumberComparer('number', MatcherType.CLOSE_TO, values).is_match({'number': 5}))

    def test_wrong_number_of_values_is_rejected_when_built(self):
        for values in ((4,), (4, 2, 1), [(4, 2, 1)]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                NumberComparer('number', MatcherType.CLOSE_TO, values)


class AbstractTestMatcher(Matcher):
    """A class solely for testing the Abstract Base Class"""

    def __init__(self, match_key_col):
        super().__init__(match_key_col)

    def is_match(self, data_record):
        raise NotImplementedError


class TestMatcher(TestCase):
    def test_cannot_build_the_abstract_classes(self):
        abstract_classes: list[Any] = [DataFilter, Matcher]

        for abstract in abstract_classes:
            with self.subTest(abstract=abstract), self.assertRaises(TypeError):
                abstract()

    def test_repr(self):
        abc_matcher = AbstractTestMatcher('some_key_field')
        assert_that(repr(abc_matcher), equal_to("AbstractTestMatcher('some_key_field')"))

    def test_get_key_value(self):
        abc_matcher = AbstractTestMatcher('some_key_field')
        test_key = frozenset(('some_key_field', MatcherType.NOTHING.value))
        assert_that(abc_matcher.get_key_val(), equal_to(test_key))

    def test_str(self):
        abc_matcher = AbstractTestMatcher('some_key_field')
        assert_that(str(abc_matcher), equal_to("Matcher for 'Nothing' matching on field 'some_key_field'"))

    def test_match(self):
        abc_matcher = AbstractTestMatcher('some_key_field')
        with self.assertRaises(NotImplementedError):
            abc_matcher.is_match({'some_key_field': 1})

    def test_match_values_is_none_without_values(self):
        self.assertIsNone(AbstractTestMatcher('some_key_field').match_values)
        self.assertIsNone(ExistsMatchers('some_key_field', MatcherType.NONE).match_values)


class TestRepr(TestCase):
    def test_repr_is_the_call_that_builds_the_matcher(self):
        expected = {
            NothingMatcher('name'): "NothingMatcher('name')",
            AnythingMatcher('name'): "AnythingMatcher('name')",
            EqualTo('name', 'Ann'): "EqualTo('name', 'Ann')",
            EqualTo('name', ('Ann', 'Bob')): "EqualTo('name', ('Ann', 'Bob'))",
            TextComparer('name', MatcherType.STARTS_WITH, 'A'): "TextComparer('name', MatcherType.STARTS_WITH, 'A')",
            NumberComparer('age', MatcherType.GREATER_THAN, 4): "NumberComparer('age', MatcherType.GREATER_THAN, 4)",
            NumberComparer(
                'age', MatcherType.CLOSE_TO, [4, 2], convert_none_to=0
            ): "NumberComparer('age', MatcherType.CLOSE_TO, (4, 2), convert_none_to=0)",
            ExistsMatchers('name', MatcherType.NOT_NONE): "ExistsMatchers('name', MatcherType.NOT_NONE)",
            DictMatchers(
                'skills', MatcherType.HAS_ENTRIES, {'a': 'b', 'c': 1}, {'e': 'f'}
            ): "DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 'b', 'c': 1}, {'e': 'f'})",
        }

        for matcher, text in expected.items():
            with self.subTest(matcher=matcher):
                self.assertEqual(repr(matcher), text)

    def test_repr_shows_the_values(self):
        self.assertNotEqual(repr(EqualTo('x', 1)), repr(EqualTo('x', 2)))
        self.assertEqual(repr(EqualTo('x', [1, 2])), "EqualTo('x', (1, 2))")
        self.assertEqual(
            repr(DictMatchers('skills', MatcherType.HAS_ENTRY, 'a', 'b')),
            "DictMatchers('skills', MatcherType.HAS_ENTRY, 'a', 'b')",
        )
        self.assertEqual(
            repr(DictMatchers('skills', MatcherType.HAS_ENTRIES, 'a', 1, 'a', 2)),
            "DictMatchers('skills', MatcherType.HAS_ENTRIES, 'a', 1, 'a', 2)",
            'A key given twice is shown twice',
        )
        self.assertEqual(
            repr(DictMatchers('skills', MatcherType.HAS_ENTRY, [{'a': 'b'}])),
            "DictMatchers('skills', MatcherType.HAS_ENTRY, {'a': 'b'})",
        )
        self.assertEqual(
            repr(NumberComparer('age', MatcherType.LESS_THAN, [4], convert_none_to=0)),
            "NumberComparer('age', MatcherType.LESS_THAN, 4, convert_none_to=0)",
        )


class TestExistenceMatcherBoundaryCases(TestCase):
    def test_key_not_in_data_record(self):
        test_data_record = {'some_other_columns': 11223344}

        for m_type in (
            MatcherType.NONE,
            MatcherType.NONE_OR_EMPTY,
            MatcherType.NOT_NONE,
            MatcherType.NOT_NONE_OR_EMPTY,
        ):
            comparer = ExistsMatchers('number_col', m_type)
            assert_that(comparer.is_match(test_data_record), equal_to(False), 'Return False when field not available.')

    def test_bad_matcher_type(self):
        with self.assertRaises(NotImplementedError):
            ExistsMatchers('Foo', MatcherType.STARTS_WITH)


class TestExistsMatchers(TestCase):
    def check(self, matcher_type, expected):
        matcher = ExistsMatchers('some_col', matcher_type)
        for value, answer in expected:
            with self.subTest(value=value):
                assert_that(matcher.is_match({'some_col': value}), equal_to(answer))

    def test_is_none(self):
        self.check(MatcherType.NONE, [(None, True), ('data', False), ('', False), ([], False)])

    def test_not_none(self):
        self.check(MatcherType.NOT_NONE, [(None, False), ('data', True), ('', True), ([], True)])

    def test_is_none_or_empty(self):
        self.check(
            MatcherType.NONE_OR_EMPTY,
            [(None, True), ('data', False), ('', True), ([], True), ({}, True), ((), True), (0, False)],
        )

    def test_not_none_or_empty(self):
        self.check(
            MatcherType.NOT_NONE_OR_EMPTY,
            [(None, False), ('data', True), ('', False), ([], False), ({}, False), ((), False), (0, True)],
        )


class TestDictMatchers(TestCase):
    def check_shared_cases(self, matcher_type):
        def is_match(*values, record):
            return DictMatchers('dumb', matcher_type, *values).is_match(record)

        list_record = {'dumb': [{'1': '2'}, {'c': 'd'}, {'a': 'b'}]}

        assert_that(is_match('a', 'b', record={'dumb': {'a': 'b'}}), equal_to(True))
        assert_that(is_match({'a': 'b'}, record={'dumb': {'a': 'b'}}), equal_to(True))
        assert_that(is_match({'foo': 'bar'}, record={'dumb': {'a': 'b'}}), equal_to(False))
        assert_that(is_match('foo', 'bar', record={'dumb': {'a': 'b'}}), equal_to(False))

        assert_that(is_match('a', 'b', record=list_record), equal_to(True))
        assert_that(is_match([{'a': 'b'}, {'1': '2'}], record=list_record), equal_to(True))
        assert_that(is_match([{'a': 'g'}, {'1': 'g'}], record=list_record), equal_to(False))

        assert_that(is_match([{'a': 'g'}, {'1': 'g'}], record={'dumb': {'a': 'b'}}), equal_to(False))
        assert_that(is_match([{'a': 'b'}, {'1': '2'}], record={'dumb': {'a': 'b'}}), equal_to(True))
        assert_that(is_match([{'a': 'b'}, {'1': '2'}], record={'dumb': None}), equal_to(False))

    def test_has_entries(self):
        self.check_shared_cases(MatcherType.HAS_ENTRIES)

        def is_match(*values, record):
            return DictMatchers('dumb', MatcherType.HAS_ENTRIES, *values).is_match(record)

        assert_that(is_match('a', 'b', 'c', 'd', record={'dumb': {'c': 'd', 'a': 'b'}}), equal_to(True))
        assert_that(
            is_match(
                [{'a': 'b'}, {'1': '2'}, {'id': 'asdf', 'identifier': 'foo'}],
                record={'dumb': [{'a': 'b'}, {'id': 'asdf', 'identifier': 'foo'}]},
            ),
            equal_to(True),
        )

    def test_has_entry(self):
        self.check_shared_cases(MatcherType.HAS_ENTRY)

    def test_dicts_match_a_field_that_holds_a_list(self):
        record = {'skills': [{'1': '2'}, {'a': 'b', 'c': 'd'}]}

        self.assertTrue(DictMatchers('skills', MatcherType.HAS_ENTRY, {'a': 'b'}).is_match(record))
        self.assertTrue(DictMatchers('skills', MatcherType.HAS_ENTRIES, {'x': 'y'}, {'a': 'b', 'c': 'd'}).is_match(record))
        self.assertFalse(DictMatchers('skills', MatcherType.HAS_ENTRIES, {'1': '2', 'a': 'b'}).is_match(record))

    def test_a_list_of_dicts_is_the_same_as_the_dicts(self):
        self.assertEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRY, [{'a': 'b'}, {'c': 'd'}]),
            DictMatchers('skills', MatcherType.HAS_ENTRY, {'a': 'b'}, {'c': 'd'}),
        )

    def test_field_that_is_not_a_dict_does_not_match(self):
        for value in ('text', 5, ['text', 5]):
            with self.subTest(value=value):
                self.assertFalse(DictMatchers('skills', MatcherType.HAS_ENTRY, 'a', 'b').is_match({'skills': value}))

    def test_list_is_not_mistaken_for_a_dict(self):
        zero_at_zero = DictMatchers('skills', MatcherType.HAS_ENTRY, 0, 0)

        self.assertFalse(zero_at_zero.is_match({'skills': [0]}), 'A list has 0 in it and 0 at index 0')
        self.assertFalse(zero_at_zero.is_match({'skills': [[0]]}))
        self.assertTrue(zero_at_zero.is_match({'skills': {0: 0}}))
        self.assertTrue(zero_at_zero.is_match({'skills': [[0], {0: 0}]}))


class TestDictMatchersBoundaryCases(TestCase):
    def test_bad_matcher_type(self):
        with self.assertRaises(NotImplementedError):
            DictMatchers('name', MatcherType.EQUAL_TO, 'a', 'b')

    def test_key_not_in_data_record(self):
        operator = DictMatchers('skills', MatcherType.HAS_ENTRY, 'a', 'b')

        self.assertFalse(operator.is_match({'other': {'a': 'b'}}))

    def test_none_or_empty_field_never_matches(self):
        operator = DictMatchers('skills', MatcherType.HAS_ENTRY, 'a', 'b')

        for empty in (None, {}, []):
            self.assertFalse(operator.is_match({'skills': empty}))

    def test_has_entries_on_list_of_dicts(self):
        record = {'skills': [{'a': 'b', 'c': 'd'}, {'e': 'f'}]}

        def is_match(*values):
            return DictMatchers('skills', MatcherType.HAS_ENTRIES, *values).is_match(record)

        self.assertTrue(is_match('a', 'b', 'c', 'd'))
        self.assertTrue(is_match('e', 'f'))
        self.assertFalse(is_match('a', 'b', 'e', 'f'), 'Both entries must be in the same dict')

    def test_every_pair_is_checked(self):
        repeated_key = DictMatchers('skills', MatcherType.HAS_ENTRIES, 'x', 1, 'x', 2)
        mixed_keys = DictMatchers('skills', MatcherType.HAS_ENTRIES, 1, 'a', 'b', 2)

        for field in ({'x': 2}, [{'x': 2}]):
            self.assertFalse(repeated_key.is_match({'skills': field}), 'A repeated key is two constraints, not one')
        for field in ({1: 'a', 'b': 2}, [{1: 'a', 'b': 2}]):
            self.assertTrue(mixed_keys.is_match({'skills': field}), 'Keys need not be sortable against each other')

    def test_key_may_be_a_matcher(self):
        for matcher_type in (MatcherType.HAS_ENTRY, MatcherType.HAS_ENTRIES):
            for field in ({'sku1': 3}, [{'sku1': 3}]):
                with self.subTest(matcher_type=matcher_type, field=field):
                    record = {'skills': field}
                    self.assertTrue(DictMatchers('skills', matcher_type, starts_with('sku'), 3).is_match(record))
                    self.assertFalse(DictMatchers('skills', matcher_type, starts_with('part'), 3).is_match(record))

    def test_key_that_no_dict_can_hold_is_rejected_when_built(self):
        with self.assertRaises(TypeError):
            DictMatchers('skills', MatcherType.HAS_ENTRIES, 'ok', True, ['bad', 'key'], 2)

    def test_key_is_looked_up_as_a_dict_does(self):
        nan = float('nan')
        operator = DictMatchers('skills', MatcherType.HAS_ENTRY, nan, 1)

        self.assertTrue(operator.is_match({'skills': {nan: 1}}), 'The same NaN object is found')
        self.assertTrue(operator.is_match({'skills': [{'a': 'b'}, {nan: 1}]}))
        self.assertFalse(operator.is_match({'skills': {float('nan'): 1}}), 'Another NaN is another key')

    def test_value_may_be_a_matcher_or_unhashable(self):
        record = {'skills': {'level': 7, 'tags': ['a', 'b']}}

        self.assertTrue(DictMatchers('skills', MatcherType.HAS_ENTRY, 'level', greater_than(5)).is_match(record))
        self.assertFalse(DictMatchers('skills', MatcherType.HAS_ENTRY, 'level', greater_than(9)).is_match(record))
        self.assertTrue(DictMatchers('skills', MatcherType.HAS_ENTRY, 'tags', ['a', 'b']).is_match(record))

    def test_no_values_are_rejected_when_built(self):
        for values in ((), ([],)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                DictMatchers('skills', MatcherType.HAS_ENTRIES, *values)

    def test_unpaired_values_are_rejected_when_built(self):
        for matcher_type, values in (
            (MatcherType.HAS_ENTRY, ('a',)),
            (MatcherType.HAS_ENTRIES, ('a',)),
            (MatcherType.HAS_ENTRIES, ('a', 'b', 'c')),
        ):
            with self.subTest(matcher_type=matcher_type, values=values), self.assertRaises(ValueError):
                DictMatchers('skills', matcher_type, *values)

    def test_has_entry_takes_one_entry(self):
        for values in (('a', 'b', 'c', 'd'), ({'a': 'b', 'c': 'd'},), ([{'a': 'b'}, {'c': 'd', 'e': 'f'}],)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                DictMatchers('skills', MatcherType.HAS_ENTRY, *values)

    def test_empty_dict_is_rejected_when_built(self):
        with self.assertRaises(ValueError):
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 'b'}, {})

    def test_list_of_dicts_must_be_the_only_value(self):
        with self.assertRaises(ValueError):
            DictMatchers('skills', MatcherType.HAS_ENTRIES, [{'a': 'b'}], {'c': 'd'})

    def test_dicts_mixed_with_other_values_are_rejected_when_built(self):
        for values in (({'a': 'b'}, 'x'), ([{'a': 'b'}, 5],)):
            with self.subTest(values=values), self.assertRaises(TypeError):
                DictMatchers('skills', MatcherType.HAS_ENTRIES, *values)


class TestMatcherEquality(TestCase):
    def test_equal_when_class_type_key_and_values_agree(self):
        self.assertEqual(EqualTo('name', 'Ann'), EqualTo('name', 'Ann'))
        self.assertEqual(hash(EqualTo('name', 'Ann')), hash(EqualTo('name', 'Ann')))
        self.assertEqual(
            NumberComparer('age', MatcherType.GREATER_THAN, 4),
            NumberComparer('age', MatcherType.GREATER_THAN, [4]),
        )
        self.assertEqual(EqualTo('name', ['Ann', 'Bob']), EqualTo('name', ('Ann', 'Bob')))
        self.assertEqual(EqualTo('name', {'Ann', 'Bob'}), EqualTo('name', {'Bob', 'Ann'}))

    def test_not_equal_when_key_type_class_or_values_differ(self):
        self.assertNotEqual(EqualTo('name', 'Ann'), EqualTo('full_name', 'Ann'))
        self.assertNotEqual(EqualTo('name', 'Ann'), EqualTo('name', 'Bob'))
        self.assertNotEqual(EqualTo('name', 'Ann'), EqualTo('name', ['Ann']), 'One value is not a list of choices')
        self.assertNotEqual(
            NumberComparer('age', MatcherType.GREATER_THAN, 4),
            NumberComparer('age', MatcherType.LESS_THAN, 4),
        )
        self.assertNotEqual(
            NumberComparer('age', MatcherType.GREATER_THAN, 4),
            NumberComparer('age', MatcherType.GREATER_THAN, 4, convert_none_to=0),
        )
        # Same matcher type and key, different class
        self.assertNotEqual(NothingMatcher('name'), AbstractTestMatcher('name'))
        self.assertNotEqual(NothingMatcher('name'), AnythingMatcher('name'))
        self.assertNotEqual(EqualTo('name', 'Ann'), 'name')

    def test_usable_as_dictionary_key(self):
        lookup = {EqualTo('name', 'Ann'): 'first', EqualTo('name', 'Bob'): 'second'}

        self.assertEqual(lookup[EqualTo('name', 'Ann')], 'first')
        self.assertEqual(lookup[EqualTo('name', 'Bob')], 'second')

    def test_dict_matchers_equality_ignores_the_order_of_entries(self):
        self.assertEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 1, 'b': 2}),
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'b': 2, 'a': 1}),
        )
        self.assertEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRIES, 'a', 1, 'b', 2),
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'b': 2, 'a': 1}),
        )
        self.assertNotEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRIES, 'a', 1, 'a', 2),
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 2}),
            'A key given twice is not the same as the key given once',
        )
        self.assertNotEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 1}),
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 2}),
        )
        self.assertNotEqual(
            DictMatchers('skills', MatcherType.HAS_ENTRY, {'a': 1}),
            DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': 1}),
        )

    def test_equality_with_a_key_matcher_that_is_not_hashable(self):
        @dataclass
        class KeyStartsWith(BaseMatcher):
            """A dataclass compares by value, so it is not hashable."""

            prefix: str

            def _matches(self, item):
                return str(item).startswith(self.prefix)

        key = KeyStartsWith('sku')
        with self.assertRaises(TypeError):
            hash(key)
        operator = DictMatchers('skills', MatcherType.HAS_ENTRY, key, 3)

        self.assertTrue(operator.is_match({'skills': {'sku1': 3}}))
        self.assertEqual(operator, DictMatchers('skills', MatcherType.HAS_ENTRY, key, 3))
        self.assertNotEqual(operator, DictMatchers('skills', MatcherType.HAS_ENTRY, key, 4))

    def test_get_key_val_ignores_the_values(self):
        self.assertEqual(EqualTo('name', 'Ann').get_key_val(), EqualTo('name', 'Bob').get_key_val())
        self.assertNotEqual(EqualTo('name', 'Ann'), EqualTo('name', 'Bob'))

    def test_hashable_with_values_that_are_not(self):
        matcher = DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': ['b']})

        self.assertEqual(hash(matcher), hash(DictMatchers('skills', MatcherType.HAS_ENTRIES, {'a': ['b']})))
        self.assertEqual(hash(EqualTo('config', {'a': 1})), hash(EqualTo('config', {'a': 2})))


class TestCombinators(TestCase):
    def setUp(self):
        self.is_ann = EqualTo('name', 'Ann')
        self.is_adult = NumberComparer('age', MatcherType.GREATER_THAN_EQUAL_TO, 18)
        self.ann_adult = {'name': 'Ann', 'age': 30}
        self.ann_child = {'name': 'Ann', 'age': 9}
        self.bob_adult = {'name': 'Bob', 'age': 30}
        self.bob_child = {'name': 'Bob', 'age': 9}

    def test_any_of(self):
        either = AnyOf(self.is_ann, self.is_adult)

        for record in (self.ann_adult, self.ann_child, self.bob_adult):
            self.assertTrue(either.is_match(record))
        self.assertFalse(either.is_match(self.bob_child))

    def test_all_of(self):
        both = AllOf(self.is_ann, self.is_adult)

        self.assertTrue(both.is_match(self.ann_adult))
        for record in (self.ann_child, self.bob_adult, self.bob_child):
            self.assertFalse(both.is_match(record))

    def test_not(self):
        not_ann = Not(self.is_ann)

        self.assertFalse(not_ann.is_match(self.ann_adult))
        self.assertTrue(not_ann.is_match(self.bob_adult))

    def test_nested(self):
        ann_or_a_child = AnyOf(self.is_ann, Not(self.is_adult))
        adult_not_ann = AllOf(self.is_adult, Not(AnyOf(self.is_ann)))

        self.assertTrue(ann_or_a_child.is_match(self.ann_adult))
        self.assertTrue(ann_or_a_child.is_match(self.bob_child))
        self.assertFalse(ann_or_a_child.is_match(self.bob_adult))
        self.assertTrue(adult_not_ann.is_match(self.bob_adult))
        self.assertFalse(adult_not_ann.is_match(self.ann_adult))

    def test_anything_matcher_is_the_exception_for_a_missing_field(self):
        no_name = {'age': 30}

        self.assertTrue(AnythingMatcher('name').is_match(no_name))
        self.assertFalse(Not(AnythingMatcher('name')).is_match(no_name))

    def test_not_matches_a_record_without_the_field(self):
        no_name = {'age': 30}

        self.assertFalse(self.is_ann.is_match(no_name))
        self.assertTrue(Not(self.is_ann).is_match(no_name))
        self.assertTrue(Not(ExistsMatchers('name', MatcherType.NOT_NONE)).is_match(no_name))
        self.assertTrue(Not(ExistsMatchers('name', MatcherType.NONE)).is_match(no_name))

    def test_needs_at_least_one_filter(self):
        for group in (AnyOf, AllOf):
            with self.subTest(group=group), self.assertRaises(ValueError):
                group()

    def test_anything_but_a_filter_is_rejected_when_built(self):
        not_a_filter: Any = 'oops'

        with self.assertRaises(TypeError):
            AnyOf(self.is_ann, not_a_filter)
        with self.assertRaises(TypeError):
            AllOf(not_a_filter)
        with self.assertRaises(TypeError):
            Not(not_a_filter)

    def test_equality_and_hash(self):
        self.assertEqual(AnyOf(self.is_ann, self.is_adult), AnyOf(EqualTo('name', 'Ann'), self.is_adult))
        self.assertEqual(hash(AnyOf(self.is_ann)), hash(AnyOf(EqualTo('name', 'Ann'))))
        self.assertNotEqual(AnyOf(self.is_ann, self.is_adult), AnyOf(self.is_adult, self.is_ann), 'Order counts')
        self.assertNotEqual(AnyOf(self.is_ann), AllOf(self.is_ann))
        self.assertNotEqual(AnyOf(self.is_ann), self.is_ann)

        self.assertEqual(Not(self.is_ann), Not(EqualTo('name', 'Ann')))
        self.assertEqual(hash(Not(self.is_ann)), hash(Not(EqualTo('name', 'Ann'))))
        self.assertNotEqual(Not(self.is_ann), Not(self.is_adult))
        self.assertNotEqual(Not(self.is_ann), self.is_ann)

    def test_repr(self):
        self.assertEqual(
            repr(AllOf(self.is_ann, Not(self.is_adult))),
            "AllOf(EqualTo('name', 'Ann'), Not(NumberComparer('age', MatcherType.GREATER_THAN_EQUAL_TO, 18)))",
        )


class TestPublicNames(TestCase):
    def test_package_exports_only_the_public_names(self):
        for name in deftlariat.core.__all__:
            self.assertIs(getattr(deftlariat, name), getattr(deftlariat.core, name))
        for name in ('logging', 'Enum', 'equal_to', 'pull_val'):
            self.assertFalse(hasattr(deftlariat, name), name)
