# Cluster on Azure Kubernetes Service

Our default setup uses an Azure Kubernetes Service (AKS) cluster running Kubernetes 1.35 with three `Standard_D4s_v5` nodes in `westeurope` with an Azure Container Registry (ACR) that allows anonymous pull. This setup also depends on the registry of the [local cluster](local-cluster.md), which must contain the converted images produced in installation steps 3 and 4.

## Installation

1. Create the Azure resources (resource group, registry, cluster). Registry names are
   globally unique, so use one that is not taken yet.

   ```bash
   az account set --subscription <your-azure-subscription-id>
   cd deploy/terraform && terraform init && terraform apply -var acr_name=<your-registry-name> -var kubernetes_version=1.35 && cd ../..
   eval "$(terraform -chdir=deploy/terraform output -raw kubeconfig_command)"
   export ACR="$(terraform -chdir=deploy/terraform output -raw acr_login_server)"
   with_acr() { sed "s|__ACR__|${ACR}|g" "$1"; }
   ```

   Step 1 switches the active kubectl context to AKS. If you later want to go back to the local cluster, run `kubectl config use-context k3d-nydus-cache`.

2. Build the images for the cache, the proxy, and the node-installer, and upload the six function images to the registry.

   ```bash
   ./deploy/aks/push-images.sh
   ```

3. Install the nydus snapshotter on every cluster node.

   ```bash
   with_acr deploy/k8s/aks/node-setup.yaml | kubectl apply -f -
   kubectl -n kube-system rollout status ds/nydus-node-setup
   ```

4. Deploy the cache and the chunk proxy.

   ```bash
   with_acr deploy/k8s/aks/cache-service.yaml | kubectl apply -f -
   with_acr deploy/k8s/aks/chunk-proxy.yaml | kubectl apply -f -
   ```

   ...and install Knative Serving (1.22.1) with Kourier, and apply our Knative
   settings once its pods are ready.

   ```bash
   kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.22.1/serving-crds.yaml
   kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.22.1/serving-core.yaml
   kubectl apply -f https://github.com/knative/net-kourier/releases/download/knative-v1.22.1/kourier.yaml
   kubectl wait --for=condition=Ready pods --all -n knative-serving --timeout=300s
   kubectl apply --server-side --force-conflicts -f deploy/k8s/aks/serving-config.yaml
   ```

5. **Only for the distant registry experiments:** we need to create an additional registry (e.g. in the US) and copy the function images to this registry as well.

   ```bash
   export ACR_EASTUS=<second-registry-name>.azurecr.io
   az acr create --resource-group "$(terraform -chdir=deploy/terraform output -raw resource_group)" --name "${ACR_EASTUS%%.*}" --location eastus --sku Standard
   az acr update --name "${ACR_EASTUS%%.*}" --anonymous-pull-enabled true
   ACR=${ACR_EASTUS} ./deploy/aks/push-images.sh
   ```

6. **Only for the Dragonfly experiments (setup 3):** install Dragonfly on the cluster.

   ```bash
   helm repo add dragonfly https://dragonflyoss.github.io/helm-charts/
   with_acr deploy/aks/dragonfly-values.yaml | helm upgrade --install dragonfly dragonfly/dragonfly --version 1.7.0 --namespace dragonfly-system --create-namespace --wait --timeout 20m -f -
   ```

7. **Only for the plain Nydus experiments on compressed images:** Use `nydusify` (see installation step 1 in [local cluster](local-cluster.md)) to compress every image into a copy tagged `nydus-zstd`. When running measurements with the distant registry from step 5, run the block once more with `${ACR_EASTUS}` instead of `${ACR}`.

   ```bash
   # nydusify cannot access the token saved by `az acr login`, so it requires a separate auth file.
   NYDUS_AUTH="$(mktemp -d)"
   TOKEN="$(az acr login --name "${ACR%%.*}" --expose-token --query accessToken -o tsv)"
   printf '{"auths":{"%s":{"auth":"%s"}}}' "${ACR}" "$(printf '00000000-0000-0000-0000-000000000000:%s' "${TOKEN}" | base64 -w0)" > "${NYDUS_AUTH}/config.json"
   # Compress every image and use :nydus-zstd tag
   for image in fn-go-hello fn-python-hello fn-java-springboot fn-node-api fn-python-ml fn-pytorch-cpu; do DOCKER_CONFIG="${NYDUS_AUTH}" nydusify convert --source "${ACR}/${image}:oci" --target "${ACR}/${image}:nydus-zstd" --compressor zstd; done
   # Remove nydus auth file again
   rm -rf "${NYDUS_AUTH}"; unset TOKEN
   ```

## Measuring
Since this repository contains results and existing results are skipped, each new run needs its own `PREFIX` environment variable value.

**Eager pulling, Dragonfly and our cache** (Section 5.4, Appendix F)

```bash
CONFIGS="1 3 4" PREFIX=<name> ./scripts/experiments/benchmark-aks.sh
```

**Our proxy with & without our cache** (Section 5.4, Appendix F)

```bash
CONFIGS="2 4" PREFIX=<name> ./scripts/experiments/benchmark-aks.sh
```

**Plain Nydus** (Section 5.4, Appendix F)

```bash
# Uncompressed, without prefetch
CONFIGS="2s 4" PREFIX=<name> ./scripts/experiments/benchmark-aks.sh
# Compressed, without prefetch
CONFIGS=2s NYDUS_TAG=nydus-zstd PREFIX=<name>-zstd ./scripts/experiments/benchmark-aks.sh
# Compressed with prefetch
CONFIGS=2s NYDUS_TAG=nydus-zstd PREFETCH=all PREFIX=<name>-defaults ./scripts/experiments/benchmark-aks.sh
# Uncompressed with prefetch
CONFIGS=2s PREFETCH=all PREFIX=<name>-prefetch ./scripts/experiments/benchmark-aks.sh
```

**Distant registry** (Section 5.4, Appendix F)
```bash
# Eager pulling, our proxy with & without our cache
SERVICE_ACR=${ACR} ACR=${ACR_EASTUS} IMAGES="fn-python-hello:8080 fn-pytorch-cpu:8080" CONFIGS="1 2 4" PREFIX=<name>-distant ./scripts/experiments/benchmark-aks.sh
# Plain Nydus, uncompressed without prefetch
SERVICE_ACR=${ACR} ACR=${ACR_EASTUS} IMAGES="fn-python-hello:8080 fn-pytorch-cpu:8080" CONFIGS="2s 4" PREFIX=<name>-distant ./scripts/experiments/benchmark-aks.sh
# Plain Nydus, compressed without prefetch
SERVICE_ACR=${ACR} ACR=${ACR_EASTUS} IMAGES="fn-python-hello:8080 fn-pytorch-cpu:8080" CONFIGS=2s NYDUS_TAG=nydus-zstd PREFIX=<name>-distant-zstd ./scripts/experiments/benchmark-aks.sh
# Plain Nydus, compressed with prefetch
SERVICE_ACR=${ACR} ACR=${ACR_EASTUS} IMAGES="fn-python-hello:8080 fn-pytorch-cpu:8080" CONFIGS=2s NYDUS_TAG=nydus-zstd PREFETCH=all PREFIX=<name>-distant-defaults ./scripts/experiments/benchmark-aks.sh
```

**Reuse across images** (Section 5.2)
```bash
./scripts/cluster/config-switch-aks.sh 4
# Second image that has the same base image as the first one
PREFIX=<name>-aks-cross-image ./scripts/experiments/benchmark-cross-image.sh fn-python-hello fn-python-ml 5
# Second image that has a different base image than the first one
PREFIX=<name>-aks-cross-image ./scripts/experiments/benchmark-cross-image.sh fn-python-hello fn-go-hello 5
```

**Registry reads** (Section 5.4, Appendix F)
```bash
# The time required to read 1 MiB from the registry, both individually and with 16 concurrent reads
BLOB="$(skopeo inspect --raw "docker://${ACR}/fn-pytorch-cpu:oci" | jq -r '.layers | max_by(.size) | .digest')"
./scripts/experiments/registry-path-probe-aks.sh analysis/results/benchmarks/real-registry/<name>-registry-path-probe.csv fn-pytorch-cpu "${BLOB}" "${ACR}" "${ACR_EASTUS}"
```

## Removing the Azure resources

```bash
az acr delete -n "${ACR_EASTUS%%.*}" --yes
cd deploy/terraform && terraform destroy -var acr_name=<your-registry-name> && cd ../..
az group list -o table # verify the resource group is deleted
```
