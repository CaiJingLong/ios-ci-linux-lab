# GitHub Actions runner usage — snapshot 2027-01-02

This is an allocation-time research record for the public [CaiJingLong/ios-ci-linux-lab](https://github.com/CaiJingLong/ios-ci-linux-lab) repository, not a CPU-utilization measurement or billing statement.

**Cutoff:** 2027-01-02 02:47:00 UTC+08:00 (2027-01-01 18:47:00 UTC). All timestamps in the accompanying CSV are UTC.

## Summary

| Runner class | Advertised CPUs | Job records | Assigned jobs | Runner seconds | Runner time | Allocated core-seconds | Allocated core-hours |
|---|---:|---:|---:|---:|---|---:|---:|
| Linux x86-64 (`ubuntu-24.04`) | 4 | 760 | 759 | 71,763 | 19h 56m 03s | 287,052 | 79.7367 |
| Linux ARM64 (`ubuntu-24.04-arm`) | 4 | 141 | 141 | 21,228 | 5h 53m 48s | 84,912 | 23.5867 |
| macOS ARM64 (`macos-26`, `xcode-27`) | 3 | 6 | 5 | 163 | 2m 43s | 489 | 0.1358 |
| **All** | — | **907** | **905** | **93,154** | **25h 52m 34s** | **372,453** | **103.4592** |

The Linux subtotal is 900 assigned jobs, 92,991 runner-seconds (25h 49m 51s), and 371,964 allocated core-seconds (103.3233 core-hours). No Windows, Intel macOS, self-hosted, unknown-class or larger-runner jobs were observed in this snapshot. All assigned jobs belonged to the GitHub Actions hosted runner group.

The macOS label breakdown is `macos-26`: four assigned jobs, 118 seconds; and `xcode-27`: two job records, one assigned job, 45 seconds. The other `xcode-27` record was cancelled before a runner was assigned.

### Job outcomes at cutoff

| Runner class | Successful | Failed | Cancelled | Skipped | Running | Total |
|---|---:|---:|---:|---:|---:|---:|
| Linux x86-64 | 461 | 296 | 1 | 1 | 1 | 760 |
| Linux ARM64 | 62 | 79 | 0 | 0 | 0 | 141 |
| macOS ARM64 | 3 | 2 | 1 | 0 | 0 | 6 |
| **All** | **526** | **377** | **2** | **1** | **1** | **907** |

Of the 905 assigned jobs, 904 had finished at the cutoff (93,112 runner-seconds), and one was still running (42 seconds accrued, 168 allocated core-seconds). The Linux job cancelled *after* runner assignment consumed 3,616 seconds and is included. The macOS job cancelled *without* a runner had zero allocation despite 15m 02s of elapsed API time; the skipped job also had zero allocation.

## Coverage

- Repository creation: 2026-12-29 14:11:38 UTC.
- Earliest workflow run: 2026-12-29 14:15:38 UTC; latest run created before the cutoff: 2027-01-01 18:46:15 UTC.
- 757 unique workflow-run IDs across 517 distinct workflow IDs; 758 run attempts (one rerun). As of the cutoff: 456 workflow runs succeeded, 300 failed, and one was running.
- All eight run-list pages and all 757 corresponding workflow-job lists were fetched successfully. Exactly 907 unique job IDs were returned (906 first-attempt jobs and one second-attempt job). There were no duplicate job IDs.
- Run [52691101700](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/52691101700) has two attempts; both job records are retained. Run [53087629764](https://github.com/CaiJingLong/ios-ci-linux-lab/actions/runs/53087629764) returned zero jobs; it contributes no runner time.
- One job was still running at cutoff but its later final result was observable during collection. The CSV records both its cutoff status and observed final conclusion; its duration is clipped at cutoff.

## Method

1. Enumerate the public GitHub REST API `GET /repos/CaiJingLong/ios-ci-linux-lab/actions/runs?per_page=100&page=N` through the last page. Filter to run creation time at or before the cutoff and deduplicate by run ID.
2. For every included run, use `GET /repos/CaiJingLong/ios-ci-linux-lab/actions/runs/{run_id}/jobs?filter=all&per_page=100&page=N`. The `filter=all` option includes jobs from previous rerun attempts. Paginate if necessary and deduplicate by job ID.
3. Use each job's runner label, runner assignment metadata, `started_at`, and `completed_at`. An assigned hosted job has a nonzero runner ID and the GitHub Actions runner group. A skipped or never-assigned job contributes zero. For an assigned job that started before the cutoff, use `max(0, min(completed_at, cutoff) - started_at)`; for an unfinished job, substitute cutoff for the missing or later completion timestamp. Jobs not yet started do not contribute runner time.
4. Multiply each counted job's seconds by the advertised CPU count corresponding to its actual runner label, then sum; divide by 3,600 for core-hours. Runner-hours are the sum of assigned job durations, not end-to-end wall time of the project, and concurrent jobs contribute independently.
5. The CPU multipliers are the **standard GitHub-hosted runner specifications for public repositories**, which are 4 CPUs for both observed Linux labels and 3 CPUs (M1) for the observed macOS ARM64 labels. See [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#standard-github-hosted-runners-for-public-repositories). The private-repository sizes and billing multipliers are not used. For the API schema and pagination, see [Workflow runs REST endpoints](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository) and [Workflow jobs REST endpoints](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run).

The CSV, [runner-usage-2027-01-02.csv](runner-usage-2027-01-02.csv), contains only public run/job IDs, attempt, runner label, observed timestamps, assignment marker, advertised CPU count, cutoff duration, calculated core-seconds and cutoff/final outcome. It deliberately omits runner identifiers/names, logs, and unrelated metadata. It has 907 data rows and is 101,577 bytes.

- CSV SHA-256: `f0646809bc0c01a50e52c62067d72c14af47166f4aad69d4f5eee52c16cc8149`
- CSV Git blob SHA-1: `eea4a87f26fec4ed8d26447900c1fc5183eab7b6`

To independently reproduce the totals from the retained snapshot:

```python
import csv
from collections import defaultdict

rows = list(csv.DictReader(open("runner-usage-2027-01-02.csv", newline="")))
assert len(rows) == len({r["job_id"] for r in rows}) == 907
by_label = defaultdict(lambda: [0, 0])
for r in rows:
    by_label[r["runner_label"]][0] += int(r["runner_seconds_at_cutoff"])
    by_label[r["runner_label"]][1] += int(r["allocated_core_seconds_at_cutoff"])
for label, (runner_s, core_s) in sorted(by_label.items()):
    print(label, runner_s, core_s, core_s / 3600)
assert sum(x[0] for x in by_label.values()) == 93154
assert sum(x[1] for x in by_label.values()) == 372453
```

## Limitations

This count represents allocated runner capacity, including setup, compilation, tests, artifact production and post-job steps during the API-reported execution interval. It does **not** measure actual CPU scheduling/usage, compiler-only time, GPU use, storage, artifact bandwidth, or actual billed minutes. A runner's advertised CPU count is not a claim about physical-core equivalence across operating systems. Queue waiting before runner assignment is not counted. The repository is public and the observed runner labels are standard GitHub-hosted runners, for which GitHub documents free usage in public repositories; the calculation is therefore not a monetary cost claim.

Later workflow runs, later reruns, and any time accrued after the cutoff are intentionally excluded. The API snapshot is limited to runs and jobs retained and exposed by GitHub at collection time; deleted or otherwise missing historical records cannot be measured.
