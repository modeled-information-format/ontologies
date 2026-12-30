#!/usr/bin/env python3
"""Tests of the conditions in .github/workflows/release.yml: only the push of a
version tag signs, publishes, or republishes the site. A run started by hand is a
dry run on every ref, on a version tag too.

No workflow is started: the conditions are evaluated here, as GitHub does it.
Run directly:

    python3 scripts/tests/test_release_workflow.py
"""
import re
import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "release.yml"

TOKEN = re.compile(r"\s*(?:(&&|\|\||==|!=|!|\(|\)|,)|'((?:[^']|'')*)'|([A-Za-z_][\w.*-]*)|(\d+))")


def evaluate(expression, context):
    """The value of a GitHub expression: the operators, `startsWith`, `contains`."""
    expression = re.sub(r"^\$\{\{(.*)\}\}$", r"\1", str(expression).strip(), flags=re.S).strip()
    tokens, at = [], 0
    while at < len(expression):
        match = TOKEN.match(expression, at)
        if not match:
            raise ValueError(f"cannot read {expression[at:]!r}")
        kind = match.lastindex
        value = match[kind].replace("''", "'") if kind == 2 else match[kind]
        tokens.append((("op", "text", "name", "number")[kind - 1], value))
        at = match.end()
    tokens.append(("end", ""))
    pos = 0

    def take(value=None):
        nonlocal pos
        if value is not None and tokens[pos] != ("op", value):
            raise ValueError(f"expected {value!r} in {expression!r}")
        pos += 1
        return tokens[pos - 1]

    def either():
        value = both()
        while tokens[pos] == ("op", "||"):
            take()
            other = both()
            value = value or other
        return value

    def both():
        value = compare()
        while tokens[pos] == ("op", "&&"):
            take()
            other = compare()
            value = value and other
        return value

    def compare():
        value = single()
        while tokens[pos] in (("op", "=="), ("op", "!=")):
            equal = take()[1] == "=="
            value = (value == single()) == equal
        return value

    def single():
        kind, value = take()
        if (kind, value) == ("op", "!"):
            return not single()
        if (kind, value) == ("op", "("):
            inner = either()
            take(")")
            return inner
        if kind == "text":
            return value
        if kind == "name" and tokens[pos] == ("op", "("):
            take()
            arguments = [either()]
            while tokens[pos] == ("op", ","):
                take()
                arguments.append(either())
            take(")")
            text, part = (str(a or "") for a in arguments)
            return {"startsWith": text.startswith, "contains": text.__contains__}[value](part)
        if kind == "name":
            return {"true": True, "false": False}.get(value, context.get(value, ""))
        raise ValueError(f"cannot read {expression!r}")

    result = either()
    if tokens[pos][0] != "end":
        raise ValueError(f"cannot read the end of {expression!r}")
    return result


def runs(jobs, context):
    """Every (job, step or None) of the workflow that runs, if nothing fails.

    A job is skipped when one that it needs is skipped, as GitHub does it for a
    condition without a status function.
    """
    done = {}

    def job_runs(name):
        if name not in done:
            needs = jobs[name].get("needs", [])
            needs = [needs] if isinstance(needs, str) else needs
            done[name] = all([job_runs(n) for n in needs]) and bool(evaluate(jobs[name].get("if", "true"), context))
        return done[name]

    ran = set()
    for name, job in jobs.items():
        if job_runs(name):
            ran.add((name, None))
            for step in job.get("steps", []):
                if evaluate(step.get("if", "true"), context):
                    ran.add((name, step.get("name", step.get("uses"))))
    return ran


def publishing(jobs):
    """Every (job, step or None) that signs, publishes, or starts a publication."""
    calls = re.compile(r"attest|sign|vex")
    uses = re.compile(r"attest|gh-release|create-github-app-token")
    commands = re.compile(r"gh release (?!view|list|download)|gh workflow run|gh api|git push|cosign")
    found = set()
    for name, job in jobs.items():
        if calls.search(job.get("uses", "").rsplit("/", 1)[-1]):
            found.add((name, None))
        for step in job.get("steps", []):
            if uses.search(step.get("uses", "")) or commands.search(step.get("run", "")):
                found.add((name, step.get("name", step.get("uses"))))
    return found


def guards(jobs):
    """The own conditions of every job and step that needs one, by (job, step or None).

    `verify` is among them: it can only fail in a run that attests nothing. A step in a
    job with a condition is covered by it, so the job is listed and not the step.
    """
    found = {}
    for name, step in publishing(jobs) | {("verify", None)}:
        if "if" in jobs[name] or step is None:
            found[name, None] = jobs[name].get("if", "true")
        else:
            steps = {s.get("name", s.get("uses")): s for s in jobs[name]["steps"]}
            found[name, step] = steps[step].get("if", "true")
    return found


def context(event, kind, name):
    return {
        "github.event_name": event,
        "github.ref_type": kind,
        "github.ref_name": name,
        "github.ref": f"refs/{'tags' if kind == 'tag' else 'heads'}/{name}",
    }


class ReleaseWorkflow(unittest.TestCase):
    def setUp(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        self.triggers = workflow["on"]
        self.jobs = workflow["jobs"]
        self.publishing = publishing(self.jobs)

    def ran(self, *event):
        return runs(self.jobs, context(*event))

    def test_a_version_tag_and_a_run_by_hand_are_the_only_triggers(self):
        self.assertEqual(self.triggers, {"push": {"tags": ["v*.*.*"]}, "workflow_dispatch": None})

    def test_the_jobs_and_steps_that_publish_are_known(self):
        self.assertEqual(
            {job for job, _ in self.publishing},
            {"build", "sbom", "attest-sast", "attest-sca", "attest-iac-license", "vex", "publish", "republish-site"},
        )

    def test_every_job_that_may_write_elsewhere_is_known(self):
        """A job that publishes in a way that `publishing` does not know needs a permission."""
        harmless = {"security-events", "pull-requests"}  # the gates report their findings
        writers = {
            name for name, job in self.jobs.items()
            if job.get("permissions") == "write-all"
            or any(level == "write" and scope not in harmless for scope, level in (job.get("permissions") or {}).items())
        }
        self.assertEqual(writers - {job for job, _ in self.publishing}, set())

    def test_each_condition_alone_stops_a_run_by_hand(self):
        """Not only through `needs`: a job stays skipped if the one before it changes."""
        conditions = guards(self.jobs)
        self.assertEqual(len(conditions), 9)
        for place, condition in conditions.items():
            with self.subTest(place=place):
                self.assertFalse(evaluate(condition, context("workflow_dispatch", "tag", "v1.2.3")))
                self.assertTrue(evaluate(condition, context("push", "tag", "v1.2.3")))

    def test_a_pushed_tag_runs_every_job_and_step(self):
        everything = {(name, None) for name in self.jobs} | {
            (name, step.get("name", step.get("uses"))) for name, job in self.jobs.items() for step in job.get("steps", [])
        }
        self.assertEqual(self.ran("push", "tag", "v1.2.3"), everything)

    def test_a_pushed_prerelease_tag_publishes_and_leaves_the_site(self):
        missing = self.publishing - self.ran("push", "tag", "v1.2.3-rc.1")
        self.assertEqual({job for job, _ in missing}, {"republish-site"})

    def test_a_run_by_hand_publishes_nothing_on_any_ref(self):
        for ref in (("tag", "v1.2.3"), ("tag", "v1.2.3-rc.1"), ("branch", "main")):
            with self.subTest(ref=ref):
                ran = self.ran("workflow_dispatch", *ref)
                self.assertEqual(self.publishing & ran, set())
                self.assertNotIn(("verify", None), ran)
                self.assertIn(("gate-sast", None), ran)
                self.assertIn(("sbom", "Generate CycloneDX SBOM"), ran)

    def test_the_evaluation_sees_a_condition_that_only_looks_at_the_ref(self):
        self.jobs["publish"]["if"] = "startsWith(github.ref, 'refs/tags/')"
        self.jobs["publish"]["needs"] = ["meta"]
        self.assertIn(("publish", None), self.ran("workflow_dispatch", "tag", "v1.2.3"))


if __name__ == "__main__":
    unittest.main()
