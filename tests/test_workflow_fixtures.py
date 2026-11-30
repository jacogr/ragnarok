# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Validate duplicate-safe workflows and complete or reproducible focused Unit dispatch."""
from pathlib import Path
import unittest
from workflow_fixtures import event_context, expression, selected_families, workflow

ROOT = Path(__file__).resolve().parents[1]


class WorkflowConfigurationTests(unittest.TestCase):
    """Configuration accepted locally must not conceal duplicate keys that GitHub rejects."""

    def test_duplicate_explicit_defaults_refuse(self):
        """An appended input must not silently consume its predecessor's default value."""
        text = 'input:\n  type: boolean\n  default: false\n  default: jit\n'
        with self.assertRaisesRegex(ValueError, 'Duplicate workflow key default'):
            workflow(text)

    def test_merge_overrides_and_owned_results_remain_valid(self):
        """Explicit values may override an anchored default, without sharing caller mutations."""
        text = 'base: &base\n  run: first\nstep:\n  <<: *base\n  run: second\n'
        value = workflow(text)
        self.assertEqual(value['step']['run'], 'second')
        value['step']['run'] = 'changed'
        self.assertEqual(workflow(text)['step']['run'], 'second')

    def test_committed_workflows_have_valid_input_defaults(self):
        """Parse each real workflow and check the declared dispatch types, rather than field ordering."""
        for path in sorted((ROOT/'.github/workflows').glob('*.yml')):
            with self.subTest(workflow=path.name):
                value = workflow(path.read_text())
                # An input-free manual trigger may use an explicit null mapping.
                dispatch = value.get('on', {}).get('workflow_dispatch') or {}
                for field in dispatch.get('inputs', {}).values():
                    if 'default' not in field:
                        continue
                    if field['type'] == 'boolean':
                        self.assertIs(type(field['default']), bool)
                    elif field['type'] == 'choice':
                        self.assertIn(field['default'], field['options'])
                    elif field['type'] == 'string':
                        self.assertIsInstance(field['default'], str)


class UnitDispatchTests(unittest.TestCase):
    """Focused retries retain the original family and seed without narrowing automatic verification."""

    def setUp(self):
        """Read the production workflow so tests exercise its actual selection expressions."""
        self.text = (ROOT/'.github/workflows/ci.yml').read_text()
        self.configuration = workflow(self.text)
        self.complete = selected_families(self.text, 'unit', event_context())

    def test_each_focused_dispatch_reproduces_its_declared_family(self):
        """Every offered shard executes exactly its original suite family with the requested seed."""
        options = self.configuration['on']['workflow_dispatch']['inputs']['unit_shard']['options']
        self.assertEqual(set(options)-{'all'},
                         {row['shard'] for row in self.complete if row['group'] == 'suites'})
        for shard in options:
            if shard == 'all':
                continue  # Complete requests retain the corpus jobs and are checked separately.
            with self.subTest(shard=shard):
                context = event_context('workflow_dispatch', suite='unit')
                context['github']['run_id'] = 'new-run'
                context['inputs'].update(unit_shard=shard, unit_seed='46414299135')
                expected = next(row for row in self.complete if row['shard'] == shard)
                self.assertEqual(selected_families(self.text, 'unit', context), [expected])
                self.assertEqual(expression(self.configuration['jobs']['unit']['env']['CI_SHARD_SEED'],
                                            context), '46414299135')

    def test_automatic_and_complete_requests_keep_every_family(self):
        """Automatic and full verification preserve corpus and suite coverage even with replay inputs."""
        contexts = [
            event_context(),
            event_context('pull_request', action='labeled', label='ci:unit'),
            event_context('pull_request', action='labeled', label='ci:full'),
            event_context('workflow_dispatch', suite='full'),
        ]
        for context in contexts:
            # Replay inputs belong to an explicit manual Unit request.
            context['inputs'].update(unit_shard='13/15', unit_seed='46414299135')
            self.assertEqual(selected_families(self.text, 'unit', context), self.complete)
        context = event_context('workflow_dispatch', suite='unit')
        for selection in ('all', ''):
            # Both the declared default and an absent optional value preserve complete execution.
            context['inputs']['unit_shard'] = selection
            self.assertEqual(selected_families(self.text, 'unit', context), self.complete)
        self.assertEqual({row['group'] for row in self.complete}, {'suites', 'corpus'})

    def test_default_and_automatic_seeds_use_the_current_run(self):
        """A prior seed applies only to manual Unit verification and empty input selects the run ID."""
        contexts = [
            event_context(),
            event_context('pull_request', action='labeled', label='ci:unit'),
            event_context('workflow_dispatch', suite='full'),
            event_context('workflow_dispatch', suite='unit'),
        ]
        source = self.configuration['jobs']['unit']['env']['CI_SHARD_SEED']
        for context in contexts:
            context['github']['run_id'] = 'new-run'
            context['inputs']['unit_seed'] = (
                '' if context['inputs']['suite'] == 'unit' else '46414299135')
            self.assertEqual(expression(source, context), 'new-run')


if __name__ == '__main__':
    unittest.main()
