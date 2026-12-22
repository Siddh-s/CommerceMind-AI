# Documenting a change

Keep one logical feature or fix per commit. Use a short verb-led subject and explain the reason, the trade-off, and what was tested in the commit body.

1. Update the README when an end-to-end capability changes. Use the runbook for exact commands, prerequisites, costs, and failure recovery.
2. Add a changelog entry explaining what changed, why it matters, how to try it and what remains unverified.
3. Run the checks below. For a cloud or model change, record any additional checks separately. A local unit test does not prove a remote job succeeded.
4. Review the staged diff. Keep credentials, signed URLs, workspace identifiers, downloaded records, review text exports, model files and local paths out of commits. Use synthetic examples and aggregate validation reports.
5. Push verified work to the agreed repository and check that the remote branch points to the intended commit.

```sh
python3 -m unittest -v
python3 -m compileall -q *.py
git diff --cached --check
git diff --cached --stat
```
