# Measurement results and figures

The tables and figures of the thesis are built from the files in `analysis/results/`. All the measurements are in `benchmarks/`, and the scripts in `scripts/summaries/` create summary tables in `summaries/`. All commands below should be run from the repository root.

To summarize a new run, take the environment variable `PREFIX` value you selected for that run and use it in place of the prefix shown in the commands that follow (such as ladder).

## Chapter 3: chunk overlap

Files: all files in `overlap/`

These are the compressed results of the [overlap analysis](overlap-and-simulation.md#overlap-analysis).

```bash
# Unpack the result files
for file in analysis/results/overlap/*.json.xz; do xz -dc "${file}" > "analysis/results/$(basename "${file%.xz}")"; done

# Startup bytes read and their overlap with full image data
python3 scripts/overlap/compare-startup-to-full.py

# Build the figure
uv run --with-requirements scripts/overlap/requirements.txt scripts/overlap/visualize.py analysis/results/overlap-full.json analysis/results/figures/full
```

## Section 5.2: registry traffic

Files: `summaries/deduplication/registry-traffic-corpus.csv`, `rig-cross-image-pool-summary.csv`, `summaries/plain-nydus/plain-uncompressed-traffic-summary.csv`, `plain-zstd-traffic-summary.csv`, and the files starting with `aks-cross-image` in `benchmarks/deduplication/`

```bash
# Registry requests of the six images on three nodes
python3 scripts/summaries/summarize-registry-traffic.py --windows analysis/results/benchmarks/deduplication/registry-traffic-windows-20260823T193519.csv --log analysis/results/benchmarks/deduplication/registry-requests-20260823T1937.log.xz --out analysis/results/summaries/deduplication/registry-traffic-corpus.csv

# Registry requests of plain Nydus without prefetch (compressed and uncompressed)
for kind in "zstd 20261102T032236 20261111T003549" "uncompressed 20261102T032553 20261111T004122"; do
  set -- ${kind}
  python3 scripts/summaries/summarize-registry-traffic.py --windows "analysis/results/benchmarks/deduplication/registry-traffic-windows-$2.csv" --log analysis/results/benchmarks/plain-nydus/plain-registry-requests-20261102.log.xz --end-slack-seconds 1 --out /tmp/first.csv
  python3 scripts/summaries/summarize-registry-traffic.py --windows "analysis/results/benchmarks/deduplication/registry-traffic-windows-$3.csv" --log analysis/results/benchmarks/plain-nydus/plain-registry-requests-20261111.log.xz --end-slack-seconds 1 --out /tmp/second.csv
  (cat /tmp/first.csv; tail -n +2 /tmp/second.csv) > "analysis/results/summaries/plain-nydus/plain-$1-traffic-summary.csv"
done

# Cold start of a second image after the first image filled the cache
python3 scripts/summaries/summarize-rig-cross-image.py --cell-prefix rig-cross-image-pool
```

## Section 5.3 and Appendix B: cold-start latency

Files: `summaries/cold-start/ladder-summary.csv` (setups 2 and 4 from `ladder-pool-summary.csv`), `ladder-ratios.csv`, `ladder-pool-ratios.csv`, and `summaries/plain-nydus/plain-prefetch-zstd100k-summary.csv`

```bash
# Cold starts of the six images in every setup
python3 scripts/summaries/summarize-distance.py --prefix ladder
python3 scripts/summaries/summarize-distance.py --prefix ladder-pool

# Speedups between the setups + confidence intervals
python3 scripts/summaries/summarize-ladder-ratios.py --prefix ladder
python3 scripts/summaries/summarize-ladder-ratios.py --prefix ladder-pool

# Compressed plain Nydus with prefetch off & on + our cache
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch-zstd100k --cells fn-go-hello:nydus-zstd,fn-java-springboot:nydus-zstd,fn-node-api:nydus-zstd,fn-python-ml:nydus-zstd
```

## Section 5.4: registry distance

Files: `summaries/distance-bandwidth/distance-pool-summary.csv`, `distance100k-summary.csv`, `summaries/plain-nydus/plain-defaults-distance100k-summary.csv`, `summaries/real-registry/aks-summary.csv`, `aks-pool-summary.csv`, and for the figure the folders `benchmarks/distance-bandwidth/distance100k`, `benchmarks/distance-bandwidth/distance-pool` and `benchmarks/plain-nydus/plain-defaults-distance100k`

```bash
## Registry distances: 0, 10, 25, 50, 80 and 100 ms
# Cold starts of setup 2 + all registry distances, & setup 4 for fn-python-ml at 80 ms
python3 scripts/summaries/summarize-distance100k.py --prefix distance-pool

# Cold starts of setups 1 and 4 + all registry distances
python3 scripts/summaries/summarize-distance100k.py --prefix distance100k

# Plain Nydus with default settings and our cache + all registry distances
python3 scripts/summaries/summarize-plain-defaults-distance.py

# Eager pulling, Dragonfly and our cache on AKS + registry in the cluster's region (West Europe) and in East US
python3 scripts/summaries/summarize-aks.py

# Our proxy and our cache on AKS + registry in the cluster's region (West Europe) and in East US
python3 scripts/summaries/summarize-aks.py --run aks-pool
```

## Appendix C: plain Nydus

Files: the files in `summaries/plain-nydus/` with `100k` in their name, and `plain-prefetch-summary.csv`. The table uses `plain-prefetch-uncompressed100k-summary.csv` for the uncompressed rows, `plain-prefetch100k-summary.csv` for the compressed rows of fn-python-hello and fn-pytorch-cpu, and `plain-prefetch-zstd100k-summary.csv` (see Section 5.3) for the other compressed rows. The results without added delay are the files starting with `plain-prefetch-adjacent100k`.

```bash
# At 80 ms registry delay: uncompressed images, prefetch off and on + our cache
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch-uncompressed100k --cells fn-go-hello:nydus-none,fn-python-hello:nydus-none,fn-java-springboot:nydus-none,fn-node-api:nydus-none,fn-python-ml:nydus-none,fn-pytorch-cpu:nydus-none

# At 80 ms registry delay: compressed fn-python-hello and fn-pytorch-cpu
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch100k --cells fn-python-hello:nydus-none,fn-pytorch-cpu:nydus-none,fn-python-hello:nydus-zstd,fn-pytorch-cpu:nydus-zstd

# At 80 ms registry delay: speedup of our cache over plain Nydus for each image, compression and prefetch on and off
python3 scripts/summaries/compare-plain-with-cache.py --prefix plain-prefetch-zstd100k --cells fn-go-hello:nydus-none,fn-go-hello:nydus-zstd,fn-java-springboot:nydus-none,fn-java-springboot:nydus-zstd,fn-node-api:nydus-none,fn-node-api:nydus-zstd,fn-python-ml:nydus-none,fn-python-ml:nydus-zstd

# At 80 ms registry delay: compressed against uncompressed plain Nydus
python3 scripts/summaries/summarize-zstd-vs-uncompressed.py --prefix plain-prefetch-zstd100k --images fn-go-hello,fn-java-springboot,fn-node-api,fn-python-ml

# Without added delay: compressed images, prefetch off and on + our cache
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch-adjacent100k --rtt 0 --cells fn-go-hello:nydus-zstd,fn-python-hello:nydus-zstd,fn-java-springboot:nydus-zstd,fn-node-api:nydus-zstd,fn-python-ml:nydus-zstd,fn-pytorch-cpu:nydus-zstd

# Without added delay: all uncompressed images
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch-adjacent100k --rtt 0 --cells fn-go-hello:nydus-none,fn-python-hello:nydus-none,fn-java-springboot:nydus-none,fn-node-api:nydus-none,fn-python-ml:nydus-none,fn-pytorch-cpu:nydus-none --output analysis/results/summaries/plain-nydus/plain-prefetch-adjacent100k-uncompressed-summary.csv

# Without added delay: speedup of our cache over plain Nydus for each image, compression and prefetch setting
python3 scripts/summaries/compare-plain-with-cache.py --prefix plain-prefetch-adjacent100k --rtt 0 --cells fn-go-hello:nydus-none,fn-go-hello:nydus-zstd,fn-python-hello:nydus-none,fn-python-hello:nydus-zstd,fn-java-springboot:nydus-none,fn-java-springboot:nydus-zstd,fn-node-api:nydus-none,fn-node-api:nydus-zstd,fn-python-ml:nydus-none,fn-python-ml:nydus-zstd,fn-pytorch-cpu:nydus-none,fn-pytorch-cpu:nydus-zstd

# Without added delay: uncompressed images against the same measurements of the cold-start run (Section 5.3)
python3 scripts/summaries/compare-prefetch-with-ladder.py --prefix plain-prefetch-adjacent100k --rtt 0 --images fn-go-hello,fn-python-hello,fn-java-springboot,fn-node-api,fn-python-ml,fn-pytorch-cpu

# Initial prefetch run, where packet loss happens in the default network queue as soon as prefetch is enabled
python3 scripts/summaries/summarize-plain-prefetch.py --prefix plain-prefetch
```

## Appendix D: registry bandwidth

Files: `summaries/distance-bandwidth/bandwidth-summary.csv`, `summaries/cluster-size/second-replica-summary.csv`

```bash
## Registry bandwidths: 100, 250, 400, 600, 1000 and 2500 Mbit/s, and 10 Gbit/s (no added delay)
## Registry distances: 0, 10, 25, 50, 80 and 100 ms (at 600 Mbit/s)
# All registry distance measurements and every bandwidth measurement, with each cold start divided into the time spent starting the application, downloading the image, and waiting for the other pod
python3 scripts/summaries/summarize-bandwidth.py # Use the existing measurements
python3 scripts/summaries/summarize-bandwidth.py --prefix <name> # Use your measurements

# The slowdown of a cold start when two pods start at the same time, at 600 Mbit/s (no additional delay)
python3 scripts/summaries/summarize-second-replica.py
```

## Appendix E: cluster size

Files: `summaries/cluster-size/cluster-size-final-summary.csv`, `cluster-size-final-defaults-summary.csv`, `cluster-size100k-summary.csv`, and `summaries/distance-bandwidth/emulator-queue-check-summary.csv`

```bash
# Eager pulling, plain Nydus, our proxy + cache on 2, 3, 5 and 7 nodes
python3 scripts/summaries/summarize-cluster-size100k.py --prefix cluster-size-final

# Plain Nydus (with its defaults) on 2, 3, 5 and 7 nodes
python3 scripts/summaries/summarize-cluster-size100k.py --prefix cluster-size-final-defaults

# Cold starts and registry traffic of each setup on 2, 3, 5 and 7 nodes
python3 scripts/summaries/summarize-cluster-size100k.py

# Packets the emulator drops with its default queue of 1,000 packets
python3 scripts/summaries/summarize-distance.py --prefix emulator-queue-check
```

## Appendix F: Azure registry

Files: `summaries/real-registry/aks-summary.csv`, `aks-pool-summary.csv`, `aks-plain-nydus-summary.csv`, the files ending in `-ratios.csv`, and `benchmarks/real-registry/aks-plain-nydus/aks-plain-nydus-registry-path-probe.csv`

```bash
# Eager pulling, Dragonfly and our cache on Azure, with the registry in the cluster's region (West Europe) and in East US
python3 scripts/summaries/summarize-aks.py

# Our proxy and our cache on Azure, with the registry in the cluster's region (West Europe) and in East US
python3 scripts/summaries/summarize-aks.py --run aks-pool

# Plain Nydus, compressed and uncompressed, prefetch off and on + our cache
python3 scripts/summaries/summarize-aks.py --run aks-plain-nydus
```

## Appendix G: cache throughput and failures

Files: `summaries/cache-operation/serving-capacity-summary.csv`, `summaries/cache-operation/degradation-slow-summary.csv`

```bash
# Chunk reads per second the cache serves
python3 scripts/summaries/summarize-serving-capacity.py

# Cold starts with a slowed-down cache
python3 scripts/summaries/summarize-degradation-slow.py
```

## Appendix H: trace simulation

Files: all files in `simulation/`, `summaries/production-week/` and `benchmarks/production-week/`, and `chunks-live-touched.json`

```bash
python3 scripts/summaries/summarize-live-hour.py analysis/results/benchmarks/production-week/live-hour-config2s-20261112T095228 > analysis/results/summaries/production-week/live-hour-config2s-summary.txt

# Replayed hour with our proxy, our cache and plain Nydus, compared with the simulation
python3 scripts/summaries/summarize-live-hour.py analysis/results/benchmarks/production-week/live-hour-config2-20260917T172038 analysis/results/benchmarks/production-week/live-hour-config4-20260917T161735 analysis/results/benchmarks/production-week/live-hour-config2s-20261112T095228
```

## Figures

Build the figures (`analysis/figures/`) of the thesis from the measurement files.

```bash
cd analysis/figures

# Figures of the evaluation
uv run --with matplotlib,pandas make_eval_figures.py

# Figures of the trace simulation
uv run --with matplotlib,pandas make_sim_figures.py
```
