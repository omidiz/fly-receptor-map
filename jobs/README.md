# jobs/

One YAML file per job; `scripts/kaggle_run.py` runs it (see that file's docstring for the format).
`next_job.txt` names the job the Kaggle runner notebook runs when its `JOB` setting is empty.
Each run writes `results/runs/<run_id>/` (run.json, log.txt, outputs) and pushes it to GitHub.
