# Local cluster

The local cluster is a k3d cluster with three nodes, a registry at `localhost:5000` and Knative Serving.

The host needs at least 8 GB of memory. The installation steps below also install nydusify 2.4.1 on the host, Nydus 2.3.2 and the Nydus snapshotter 0.15.0 on the nodes, and Knative 1.22.1.

## Installation

1. Install `nydusify`, `nydus-image` and `nydusd` from [Nydus](https://github.com/dragonflyoss/nydus).

   ```bash
   ./scripts/cluster/install-nydus.sh
   ```

2. Increase the limit on watched files (this does reset after reboot).

   ```bash
   sudo sysctl -w fs.inotify.max_user_instances=1024
   sudo sysctl -w fs.inotify.max_user_watches=1048576
   ```

   ... then configure the cluster and its registry, and build the cache and proxy
images along with the patched snapshotter.

   ```bash
   ./deploy/local/bootstrap.sh
   ```

3. Create the function images, upload them to the registry, and tag the six evaluation images with `oci` (eager pulling version).

   ```bash
   ./scripts/corpus/build-corpus.sh
   ```

   ```bash
   for image in fn-go-hello fn-python-hello fn-java-springboot fn-node-api fn-python-ml fn-pytorch-cpu; do docker tag "localhost:5000/${image}:latest" "localhost:5000/${image}:oci"; done
   ```

4. Start the snapshotter on the cluster and change to setup 4 (our cluster cache). The six images are also converted to uncompressed Nydus format (`nydus-none`).

   ```bash
   ./scripts/cluster/rig-bringup.sh
   ```

5. **Only for the plain Nydus experiments on compressed images:** create a
   compressed copy of each image with the tag `nydus-zstd`.

   ```bash
   for image in fn-go-hello fn-python-hello fn-java-springboot fn-node-api fn-python-ml fn-pytorch-cpu; do nydusify convert --source "localhost:5000/${image}:oci" --target "localhost:5000/${image}:nydus-zstd" --compressor zstd; done
   ```

## Measuring

Since this repository contains results and existing results are skipped, each new run needs its own `PREFIX` environment variable value.

The scripts delay the registry's traffic to emulate distance via netem. Raise the number of delayed packets this can hold at once from 1,000 to 100,000:
```bash
export LIMIT=100000
```

**Reuse across images** (Section 5.2)

```bash
./scripts/cluster/config-switch.sh 4
./scripts/cluster/registry-netem.sh on 80ms 600mbit
# Second image that has the same base image as the first one
ACR=registry.localhost:5000 CACHE_IP=10.43.0.50:8080 RESET_SCRIPT=scripts/cluster/cluster-reset.sh ./scripts/experiments/benchmark-cross-image.sh fn-python-hello fn-python-ml 5 "analysis/results/benchmarks/deduplication/rig-cross-image-<name>-fn-python-hello-fn-python-ml-rtt80ms-rate600mbit-$(date +%Y%m%dT%H%M%S).csv"
# Second image that has a different base image than the first one
ACR=registry.localhost:5000 CACHE_IP=10.43.0.50:8080 RESET_SCRIPT=scripts/cluster/cluster-reset.sh ./scripts/experiments/benchmark-cross-image.sh fn-python-hello fn-go-hello 5 "analysis/results/benchmarks/deduplication/rig-cross-image-<name>-fn-python-hello-fn-go-hello-rtt80ms-rate600mbit-$(date +%Y%m%dT%H%M%S).csv"
./scripts/cluster/registry-netem.sh off
```

**Cold starts of the six images** (Section 5.3, Appendix B)

```bash
RTTS="0 80" CONFIGS="4 2 2s 1 3" IMAGES="fn-go-hello:8080 fn-python-hello:8080 fn-java-springboot:8080 fn-node-api:8080 fn-python-ml:8080 fn-pytorch-cpu:8080" PREFIX=<name> ./scripts/experiments/benchmark-distance.sh
```

**Plain Nydus** (Section 5.3, Appendix C)

```bash
# Registry with 80 ms outgoing delay
PREFIX=<name> ./scripts/experiments/run-plain-defaults.sh
# Registry next to the cluster (0 ms outgoing delay)
RTT=0 PREFIX=<name>-adjacent ./scripts/experiments/run-plain-defaults.sh
# fn-python-hello and fn-pytorch-cpu, compressed and uncompressed, prefetch off and on
PREFIX=<name>-prefetch ./scripts/experiments/run-plain-prefetch.sh
```

**Registry distance** (Section 5.4)

```bash
PREFIX=<name>-distance ./scripts/experiments/benchmark-distance.sh
```

**Registry bandwidth** (Appendix D)

```bash
PREFIX=<name> ./scripts/experiments/benchmark-bandwidth.sh
```

**Cache throughput** (Appendix G)

```bash
./scripts/experiments/benchmark-serving-capacity.sh
```

**Cache failures** (Appendix G)

```bash
# Cache emptied, unreachable or stopped
PREFIX=<name> ./scripts/experiments/benchmark-degradation.sh
# Cache slowed down by 25 ms & 100 ms (outgoing)
MODES="slow25 slow100" PREFIX=<name>-slow ./scripts/experiments/benchmark-degradation.sh
```

### Experiments on seven nodes

We run these experiments on a cluster of seven nodes, where the environment variable `AGENTS=6` is the number of nodes besides the server. Because rebuilding the cluster removes the registry, the compressed images from step 5 have to be regenerated:

```bash
AGENTS=6 ./deploy/local/bootstrap.sh
AGENTS=6 ./scripts/cluster/rig-bringup.sh
for image in fn-go-hello fn-python-hello fn-java-springboot fn-node-api fn-python-ml fn-pytorch-cpu; do nydusify convert --source "localhost:5000/${image}:oci" --target "localhost:5000/${image}:nydus-zstd" --compressor zstd; done
```

**Registry traffic** (Section 5.2)

```bash
# Run the cold starts => the script writes the start and end time of each one to
# analysis/results/benchmarks/deduplication/registry-traffic-windows-<time>.csv
./scripts/experiments/benchmark-registry-traffic.sh

# Save every image data request from the registry's log
docker logs registry.localhost 2>&1 | grep -a 'level=info' | grep -a 'blobs/sha256' > analysis/results/benchmarks/deduplication/registry-requests.log

# Count the requests between each start and end time
python3 scripts/summaries/summarize-registry-traffic.py --windows analysis/results/benchmarks/deduplication/registry-traffic-windows-<time>.csv --log analysis/results/benchmarks/deduplication/registry-requests.log --out analysis/results/summaries/registry-traffic-<name>-summary.csv
```

**Cluster size** (Appendix E)

```bash
# fn-python-hello on 2, 3, 5 and 7 nodes
CONFIGS="4 2s 2 1" PREFIX=<name> ./scripts/experiments/benchmark-cluster-size.sh
# fn-python-ml on 3 and 7 nodes
CONFIGS="4 2s 2 1" NODE_COUNTS="3 7" IMAGES=fn-python-ml:8080 PREFIX=<name> ./scripts/experiments/benchmark-cluster-size.sh
# Plain Nydus (default settings) => fn-python-hello on 2, 3, 5 and 7 nodes
CONFIGS=2s NYDUS_TAG=nydus-zstd PREFETCH=all PREFIX=<name>-defaults ./scripts/experiments/benchmark-cluster-size.sh
# Plain Nydus (default settings) => fn-python-ml on 3 and 7 nodes
CONFIGS=2s NYDUS_TAG=nydus-zstd PREFETCH=all NODE_COUNTS="3 7" IMAGES=fn-python-ml:8080 PREFIX=<name>-defaults ./scripts/experiments/benchmark-cluster-size.sh
```

**Replaying real requests** (Appendix H)

First run steps 1 and 3 of the [trace simulation](overlap-and-simulation.md#trace-simulation).

```bash
# Our cache (including our chunk proxy)
PREFIX=<name>-live-hour ./scripts/experiments/replay-live-hour.sh 4
# Our proxy without the cache
PREFIX=<name>-live-hour ./scripts/experiments/replay-live-hour.sh 2
# Plain Nydus
PREFIX=<name>-live-hour ./scripts/experiments/replay-live-hour.sh 2s
```
