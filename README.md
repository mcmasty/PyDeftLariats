# PyDeftLariats

[![CI](https://github.com/mcmasty/PyDeftLariats/actions/workflows/CI_Build_and_test.yml/badge.svg)](https://github.com/mcmasty/PyDeftLariats/actions/workflows/CI_Build_and_test.yml)
[![PyPI](https://img.shields.io/pypi/v/PyDeftLariats.svg)](https://pypi.org/project/PyDeftLariats/)

<!-- docs-start -->

Using PyHamcrest to build a collection of data filters.

"Deft Lariats" is an anagram of "Data Filters". The name pays homage to
[hamcrest](https://github.com/hamcrest/PyHamcrest), itself an anagram of
"matchers", since this project wraps the hamcrest matchers to use as data
filters.

```console
$ pip install PyDeftLariats
```

Requires Python 3.12 or later.

Copyright (C) 2021 Tyler McMaster. Free software, licensed under the GNU
General Public License, version 3 or (at your option) any later version
(`GPL-3.0-or-later`); see [LICENSE](https://github.com/mcmasty/PyDeftLariats/blob/master/LICENSE). It comes with no warranty.

## 🧠 What PyDeftLariats Does

- **Abstracts PyHamcrest matchers into field-based matchers**, allowing structured matching against dictionary-style data records (e.g., rows in a dataset or events in a stream).
- **Provides reusable, composable matchers** for specific field keys and types: text, numbers, existence, dictionaries, etc.
- **Enables rule-style matching logic** to be implemented declaratively and extensibly.
* * *



## Example Usage

Extract specific records from the Coingecko API using PyDeftLariats.



- assuming you have jq installed

- One Record form the Coingecko API
```
{
  "name": "Mogo Inc.",
  "symbol": "NASDAQ:MOGO",
  "country": "CA",
  "total_holdings": 18,
  "total_entry_value_usd": 595494,
  "total_current_value_usd": 391423,
  "percentage_of_total_supply": 0
}
```


- Use jq to extract the record from the Coingecko API and stream to deft
- `deft` is the command line tool for PyDeftLariats

**Goal**: return all records that match any of the following criteria:
- `symbol` is `OTCMKTS:FRMO`
- `total_holdings` is greater than or equal to `1000`
- `percentage_of_total_supply` is greater than or equal to `0.1`

In code, each filter is built with the field it reads and the value it compares with,
and `AnyOf` combines them. This is the body of the `example-coingecko` command:

```python
from deftlariat import AnyOf, EqualTo, MatcherType, NumberComparer

any_filter = AnyOf(
    EqualTo('symbol', 'OTCMKTS:FRMO'),
    NumberComparer('total_holdings', MatcherType.GREATER_THAN_EQUAL_TO, 1000),
    NumberComparer('percentage_of_total_supply', MatcherType.GREATER_THAN_EQUAL_TO, 0.1),
)
for x in data:
    if any_filter.is_match(x):
        click.echo(f"Data Filter hit for record:\n{x}\n\n")
```

Running from the command line:


``` 
curl 'https://api.coingecko.com/api/v3/companies/public_treasury/bitcoin' |  jq '.companies' | deft example-coingecko
```



## Filters

Every filter has one method, `is_match(data_record)`, which returns `True` or `False`.
A filter is built once, with the values it compares with, and then used on any number of records.

| Filter | Matches a record when |
|---|---|
| `EqualTo(key, value)` | the field equals the value, or any one of a list of values |
| `TextComparer(key, matcher_type, text)` | the field, as text, starts with, contains or equals the text |
| `NumberComparer(key, matcher_type, number)` | the field is greater than, less than or close to the number |
| `ExistsMatchers(key, matcher_type)` | the field is None, or None or empty, or the reverse |
| `DictMatchers(key, matcher_type, ...)` | the field, a dict or a list of dicts, holds the entries |
| `AnythingMatcher(key)`, `NothingMatcher(key)` | always, never |
| `AnyOf(...)`, `AllOf(...)`, `Not(...)` | any, all or none of the filters inside match |

```python
from deftlariat import AllOf, DictMatchers, ExistsMatchers, MatcherType, Not, TextComparer

wanted = AllOf(
    TextComparer('name', MatcherType.STARTS_WITH, ['Micro', 'Mogo']),
    DictMatchers('listing', MatcherType.HAS_ENTRY, 'country', 'CA'),
    Not(ExistsMatchers('notes', MatcherType.NONE_OR_EMPTY)),
)

wanted.is_match({'name': 'Mogo Inc.', 'listing': {'country': 'CA'}, 'notes': 'fintech'})  # True
wanted.is_match({'name': 'Mogo Inc.', 'listing': {'country': 'US'}, 'notes': 'fintech'})  # False
```

Wrong values are reported when the filter is built: `TypeError` for the wrong kind of value,
`ValueError` for an empty value or the wrong number of values.

A filter on a field never matches a record that lacks the field, so `Not(...)` of it does.
`AnythingMatcher` is the exception: it does not look at the record.


---


## Additional Documentation

I am playing with MyST for documentation

Thus, visit [https://pydeftlariats.readthedocs.io/](https://pydeftlariats.readthedocs.io/) for more information.
