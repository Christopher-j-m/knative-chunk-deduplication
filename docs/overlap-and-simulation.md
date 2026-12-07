# Overlap analysis & trace simulation

## Overlap analysis

1) Install `nydusify` (skip this if you already set up the local cluster):

```bash
./scripts/cluster/install-nydus.sh
```

2) The analysis from Chapter 3 is run by the first script below, which also builds
its figure in `analysis/results/figures/full/`. The second script analyzes the
three inference server images:

```bash
./scripts/overlap/run-analysis.sh
./scripts/overlap/run-inference-analysis.sh
```

3) Record the chunks that an image accesses at startup (Chapter 3). For this,
the line `user_allow_other` must be added to `/etc/fuse.conf`:

```bash
echo user_allow_other | sudo tee -a /etc/fuse.conf

# Read the files each image needs to start (runtime and function code) and log which parts of the image they touch
./scripts/overlap/run-startup-trace.sh

# List every chunk in each image and flag those accessed during startup
./bin/chunk-inspector --output analysis/results/chunks-startup.json --accessed-log-dir /tmp/startup-trace --insecure fn-python-hello fn-python-ml fn-python-api fn-node-hello fn-node-api fn-go-hello fn-rust-hello fn-java-hello

# How many of these startup chunks the function images share
./bin/overlap-analyzer --input analysis/results/chunks-startup.json --corpus analysis/corpus.json --filter-role=knative-workload --accessed-only --output analysis/results/overlap-startup-workload.json
```

## Trace simulation

The simulator and the live hour replay week 1 of the [IBM Cloud Code Engine trace](https://github.com/ubc-cirrus-lab/ibm-cloud-code-engine-traces). Only week 1 is needed (about 580 MB download, 5.3 GB extracted):

```bash
mkdir -p ~/ibm-trace && cd ~/ibm-trace
for part in 1 2 3 4 5 6; do curl -fLO "https://raw.githubusercontent.com/ubc-cirrus-lab/ibm-cloud-code-engine-traces/main/compressed_data/week_1.7z.00${part}"; done
7z x week_1.7z.001 && cd -
```

1) Convert the week to CSV for the simulator to replay. With `--all`, every
application of the week is kept, not just the 200 most called ones. This step needs about 20 GB of memory.

```bash
python3 scripts/simulation/etl-ibm-trace.py --week-file ~/ibm-trace/week_1.pickle --all --out analysis/traces/ibm-7d-all.csv
```

2) Create 200 and 792 dummy images by copying the six evaluation images.

```bash
for size in 200 792; do python3 scripts/simulation/gen-churn-catalog.py --touched analysis/results/chunks-live-touched.json --images "${size}" --catalog-only --out-dir "analysis/traces/catalogs/n${size}"; done
```

3) Select 20 applications whose call frequencies range from rare to frequent, taking the hour with the most traffic in the week, and keep only the calls made during that hour.

```bash
python3 scripts/simulation/etl-live-hour.py
```

4) Simulate the week on clusters of 3, 10, 100, 1,000, and 10,000 nodes to compare our cache against plain Nydus.

```bash
python3 scripts/simulation/fit-chunk-costs.py
./scripts/simulation/run-scale-replay.sh
```

5) To compare against the simulation, run the workload from step 3 once for each
setup (`2`, `2s` and `4`) on the [local cluster](local-cluster.md):

```bash
PREFIX=<name>-live-hour ./scripts/experiments/replay-live-hour.sh <SETUP_NUMBER>
```

The simulator predicts the same hour for plain Nydus on seven nodes at 80 ms based on the chunk costs created in step 4:

```bash
./scripts/simulation/predict-plain-live-hour.sh
```
