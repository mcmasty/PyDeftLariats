# Usage

Build a filter with the field it reads and the value it compares with, then
ask it about any number of records:

```python
from deftlariat import AllOf, EqualTo, MatcherType, Not, NumberComparer

wanted = AllOf(
    NumberComparer('total_holdings', MatcherType.GREATER_THAN_EQUAL_TO, 1000),
    Not(EqualTo('country', ['US', 'CA'])),
)

wanted.is_match({'total_holdings': 2500, 'country': 'DE'})  # True
wanted.is_match({'total_holdings': 2500, 'country': 'US'})  # False
```

The [API reference](deftlariat.md) lists every filter and the values it takes.
