"""Tests for the `deft` command line interface."""

import json
import unittest
from pathlib import Path

from click.testing import CliRunner
from hamcrest import *

from deftlariat.scripts import cli

MATCHING_RECORD = '{"symbol": "OTCMKTS:FRMO", "total_holdings": 2000, "percentage_of_total_supply": 0.2}'
OTHER_RECORD = '{"symbol": "BTC", "total_holdings": 10, "percentage_of_total_supply": 0.01}'


class TestCli(unittest.TestCase):
    """Tests for the `deft` command group and its example command."""

    def run_example(self, content):
        """Run `deft example-coingecko` on a file that holds `content`."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            Path('test.json').write_text(content)
            return runner.invoke(cli.deft_cli, ['example-coingecko', '--data-file', 'test.json'], catch_exceptions=False)

    def test_command_line_interface(self):
        """Test the CLI."""
        runner = CliRunner()
        result = runner.invoke(cli.deft_cli)
        assert_that(result.exit_code, equal_to(2))  # Should be SystemExit issue, no command
        assert 'deft lariats' in result.output
        help_result = runner.invoke(cli.deft_cli, ['--help'])
        assert_that(help_result.exit_code, equal_to(0))
        assert_that(help_result.output, string_contains_in_order('--version', '--help'))

    def test_example_with_json_array(self):
        result = self.run_example(f'[{MATCHING_RECORD}]')
        assert result.exit_code == 0
        assert 'Data Filter hit' in result.output

    def test_example_with_single_json_object(self):
        """A single object is treated as a list of one record."""
        result = self.run_example(MATCHING_RECORD)
        assert result.exit_code == 0
        assert 'Data Filter hit' in result.output

    def test_example_matches_on_any_one_filter(self):
        """Each of the three filters is enough on its own."""
        failing = {'symbol': 'BTC', 'total_holdings': 10, 'percentage_of_total_supply': 0.01}
        one_filter_each = [
            failing | {'symbol': 'OTCMKTS:FRMO'},
            failing | {'total_holdings': 1000},
            failing | {'percentage_of_total_supply': 0.1},
        ]
        for record in one_filter_each:
            with self.subTest(record=record):
                result = self.run_example(json.dumps([record]))
                assert result.exit_code == 0
                assert 'Data Filter hit' in result.output

    def test_example_with_no_matching_record(self):
        result = self.run_example(f'[{OTHER_RECORD}]')
        assert result.exit_code == 0
        assert 'Data Filter hit' not in result.output

    def test_example_with_empty_input(self):
        result = self.run_example('  \n')
        assert result.exit_code == 0
        assert 'No Data found' in result.output

    def test_example_with_invalid_json(self):
        """A stream of separate JSON documents is not one JSON document."""
        result = self.run_example(f'{MATCHING_RECORD}\n{OTHER_RECORD}\n')
        assert result.exit_code == 0
        assert 'Error parsing JSON' in result.output
        assert 'Data Filter hit' not in result.output
