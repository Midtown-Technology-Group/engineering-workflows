from pathlib import Path
import unittest

import yaml


EXAMPLE = Path('examples/python')


def action_inputs(job, action):
    for step in job['steps']:
        if step.get('uses', '').startswith(action + '@'):
            return step['with']
    raise AssertionError(f'Missing {action} step')


class PythonCallerTests(unittest.TestCase):
    def setUp(self):
        # Keep the workflow key "on" a string under PyYAML's YAML 1.1 rules.
        self.caller = yaml.load((EXAMPLE / 'ci.yml').read_text(), Loader=yaml.BaseLoader)
        shared = yaml.load(Path('.github/workflows/sonar.yml').read_text(), Loader=yaml.BaseLoader)
        self.contract = shared['on']['workflow_call']
        self.scan = shared['jobs']['scan']
        self.jobs = self.caller['jobs']
        self.sonar = self.jobs['sonar']

    def test_caller_matches_workflow_call(self):
        self.assertCountEqual(self.sonar['needs'], ['integration', 'coverage'])
        self.assertRegex(
            self.sonar['uses'],
            r'^Midtown-Technology-Group/engineering-workflows/\.github/workflows/sonar\.yml@[0-9a-f]{40}$',
        )
        declared = self.contract['inputs']
        required = {name for name, spec in declared.items() if spec.get('required') == 'true'}
        self.assertEqual(required, {'project-key', 'organization'})
        self.assertEqual(declared['coverage-artifact']['default'], '')
        self.assertEqual(set(self.sonar['with']), required | {'coverage-artifact'})
        self.assertEqual(self.contract['secrets']['SONAR_TOKEN']['required'], 'true')
        self.assertEqual(self.sonar['secrets'], {'SONAR_TOKEN': '${{ secrets.SONAR_TOKEN }}'})

    def test_caller_permissions_and_events(self):
        self.assertEqual(set(self.caller['on']), {'push', 'pull_request'})
        self.assertEqual(self.caller['on']['push']['branches'], ['main'])
        for name in ('coverage', 'sonar'):
            self.assertEqual(self.jobs[name]['if'], self.scan['if'])
        for job in self.jobs.values():
            self.assertEqual(job.get('permissions', self.caller['permissions']), {'contents': 'read'})
            for step in job.get('steps', []):
                if 'uses' in step:
                    self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')

    def test_coverage_follows_scanned_revision(self):
        integration = action_inputs(self.jobs['integration'], 'actions/checkout')
        self.assertNotIn('ref', integration)
        self.assertEqual(integration['persist-credentials'], 'false')
        revision = '${{ github.event.pull_request.head.sha || github.sha }}'
        for job in (self.jobs['coverage'], self.scan):
            checkout = action_inputs(job, 'actions/checkout')
            self.assertEqual(checkout['ref'], revision)
            self.assertEqual(checkout['persist-credentials'], 'false')
        scanner = action_inputs(self.scan, 'SonarSource/sonarqube-scan-action')
        self.assertIn(f'-Dsonar.scm.revision={revision}', scanner['args'])

    def test_report_reaches_configured_path(self):
        coverage = self.jobs['coverage']
        upload = action_inputs(coverage, 'actions/upload-artifact')
        commands = '\n'.join(step.get('run', '') for step in coverage['steps'])
        self.assertIn(f"python -m coverage xml -o {upload['path']}", commands.splitlines())
        self.assertEqual(upload['if-no-files-found'], 'error')
        self.assertEqual(upload['name'], self.sonar['with']['coverage-artifact'])
        download = action_inputs(self.scan, 'actions/download-artifact')
        self.assertEqual(download['name'], '${{ inputs.coverage-artifact }}')
        report = f"{download['path']}/{Path(upload['path']).name}"
        properties = (EXAMPLE / 'sonar-project.properties').read_text().splitlines()
        self.assertIn(f'sonar.python.coverage.reportPaths={report}', properties)
