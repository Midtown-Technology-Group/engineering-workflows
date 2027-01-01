# Engineering workflows

Public-safe reusable CI infrastructure. Agent policy is maintained separately.
Repository build and test gates remain authoritative.

## Sonar scan

Start with the [Python caller](examples/python/ci.yml) and its
[sonar-project.properties](examples/python/sonar-project.properties).
On pull requests, the example keeps integration tests on GitHub's merge
candidate. Coverage and analysis use the PR head for same-repository PRs
and the pushed commit for the default branch. Fork PRs run only integration
tests.

1. Use a workflow triggered by `pull_request` and pushes to your default
   branch. Add `coverage` and `sonar` alongside your existing tests. Replace
   `integration` in `sonar.needs` with your test job ID. Give both new jobs
   only `contents: read` and keep their event conditions. Pin actions and
   reusable workflows to reviewed commit SHAs.
2. Set `project-key` and `organization` to the verified Sonar values. Pass
   only `SONAR_TOKEN` to the [shared workflow](.github/workflows/sonar.yml).
   Never use `secrets: inherit` or `pull_request_target`.
3. Adapt the dependency installation and test commands to your project.
   Keep the coverage checkout at `${{ github.event.pull_request.head.sha || github.sha }}`.
   If a job already uploads a report for that revision in the same run,
   reuse it in `sonar.needs` and pass its artifact name as `coverage-artifact`.
4. Merge the example property into `sonar-project.properties` at the repository
   root. Match the report filename under `.sonar-coverage/`, where the shared
   workflow downloads the artifact.

**Without coverage**, omit the `coverage` job and `coverage-artifact` input.
Set `sonar.needs` to your test job alone. Keep the root
`sonar-project.properties` with your source settings and omit the report path.

| Report | Property in `sonar-project.properties` |
| --- | --- |
| Python XML | `sonar.python.coverage.reportPaths` |
| JavaScript or TypeScript LCOV | `sonar.javascript.lcov.reportPaths` |
| Go coverprofile | `sonar.go.coverage.reportPaths` |

Keep source and test exclusions and specialized compiled-language scanners
in the caller repository. The shared workflow does not run caller shell commands.

## Verify the first scan

Before switching from automatic analysis, stage the workflow and configuration.
If you supply coverage, generate the report locally and check that it covers
the expected source files. Keep only one analysis mode active.

After the first CI scan, confirm the revision and any expected coverage in Sonar.
A nonempty artifact alone does not prove that Sonar imported the report.
Apply new-code gates without masking the existing backlog.

The scanner waits up to five minutes for the quality gate and attempts to
preserve the compute task receipt even on failure. Use the completed analysis
identity for feedback. A missing receipt or pending result leaves the scan
unverified.

## Run the workflow tests locally

From the repository root, use Python 3.12 and PyYAML as in
[Validate workflows](.github/workflows/validate.yml).

```sh
python -m pip install pyyaml==6.0.3
python -m unittest -v
```

Share the commit, test count and result. To reproduce a failure, use the
dotted name in parentheses with `python -m unittest -v <name>`. If you copied
the name from CI's `discover -s tests` output, prepend `tests.` to it.
The [secret checks](SECRET-SCANNING.md) run separately.
