# Chunking-Based Function Image Deduplication in Knative

## Requirements
We used an Azure Standard_D16s_v6 VM with 16 vCPU, 64 GB RAM, and a 256 GB OS
disk, running Ubuntu 24.04 LTS. The trace simulation requires about 20 GB of
RAM. The local cluster together with the images takes around 35 GB, while the overlap analysis involving the inference images needs another 100 GB, so a 256 GB disk is needed in total.

| Dependency | Tested with | Needed for |
|---|---|---|
| [Go](https://go.dev/dl/) | 1.26 | Building the cache & proxy, both clusters |
| [Python 3](https://www.python.org/downloads/) with NumPy and pandas | 3.12, NumPy 2.5, pandas 3.1 | Both clusters, summary tables (with NumPy and pandas), trace simulation |
| [Docker](https://docs.docker.com/engine/install/) | 29.7 | Both clusters, overlap analysis |
| [kubectl](https://kubernetes.io/docs/tasks/tools/) | 1.35 | Both clusters |
| [Helm](https://helm.sh/docs/intro/install/) | 3.16 | Local cluster, Dragonfly on AKS |
| [k3d](https://k3d.io/) | 5.9 (Kubernetes 1.35) | Local cluster |
| [jq](https://jqlang.org/download/) | 1.7 | Local cluster |
| [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) | 2.89 | AKS |
| [Terraform](https://developer.hashicorp.com/terraform/install) | 1.5 | AKS |
| [skopeo](https://github.com/containers/skopeo/blob/main/install.md) | 1.13 | AKS |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 0.13 | Figures |
| xz | – | Decompression of results |
| unzip, file, make, curl, git | – | Local cluster, build |
| 7zip | – | Trace simulation |

The scripts run docker without sudo, so [add your user to the docker group](https://docs.docker.com/engine/install/linux-postinstall/#add-your-user-to-the-docker-group). They also run python3 directly, so NumPy and pandas need to be available in every shell that runs a script, for instance via a venv:

```bash
sudo apt install python3.12-venv
python3 -m venv ~/venv && ~/venv/bin/pip install numpy pandas
source ~/venv/bin/activate
```

## Repository Structure
| Path | Files |
|---|---|
| `cmd/`, `pkg/` | Cluster cache, Chunk proxy, Overlap analyzer, Cache simulator, and the trace replayer |
| `deploy/` | Container builds, Kubernetes manifests, local k3d cluster & Terraform for Azure Kubernetes Service |
| `images/` | Function images of the image corpus used for the experiments |
| `scripts/` | Cluster setup (`cluster/`), experiments (`experiments/`), summary tables (`summaries/`), building the images (`corpus/`), overlap analysis (`overlap/`) and simulation (`simulation/`) |
| `analysis/results/` | Measurement files (`benchmarks/`), the corresponding summary tables (`summaries/`) and overlap and simulation results |
| `analysis/figures/` | Scripts to build the figures based on the measurement results |

## Setups
`scripts/cluster/config-switch.sh` (local cluster) and `scripts/cluster/config-switch-aks.sh` (Azure Kubernetes Service) set up the cluster for one of the following setups:

| Number | Setup in the thesis | Configuration |
|---|---|---|
| `1` | Eager pulling | Eager OCI pull without Nydus or cache |
| `2` | Our proxy without the cache | Lazy pulling (Nydus) + our chunk proxy (without our cache) |
| `2s` | Plain [Nydus](https://github.com/dragonflyoss/nydus) | Plain nydusd without our chunk proxy & cache |
| `3` | [Dragonfly](https://github.com/dragonflyoss/dragonfly) | Plain nydusd with Dragonfly |
| `4` | Our cache | Nydus lazy pull through the chunk proxy with the cluster cache |

## Build
Build all components in `cmd/`, such as the cluster cache and the chunk proxy, into `bin/`:

```bash
make build
```

## Running the experiments
- [Overlap analysis and trace simulation](docs/overlap-and-simulation.md): Production trace simulation and image overlap analysis.
- [Local cluster](docs/local-cluster.md): Local cluster setup (k3d) & experiments.
- [Azure Kubernetes Service](docs/aks.md): Azure Container Registry & Azure Kubernetes Service setup & experiments.

## Measurement results
The measurement files in `analysis/results/` are the source for all tables and figures in this thesis. See [here](docs/results.md) to see where the measurement files of each thesis section are, how the summary tables can be regenerated from them, and how the figures are built.
