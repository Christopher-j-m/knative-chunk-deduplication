#!/usr/bin/env bash
# Sets the registry connection pool size and retry count of the chunk proxy on every node, usage: proxy-registry-flags.sh <idle-conns> <retries> | show
set -euo pipefail

current_args() {
  kubectl -n kube-system get ds chunk-proxy -o jsonpath='{.spec.template.spec.containers[0].args}'
}

if [[ "${1:-}" == "show" ]]; then
  current_args | jq -r '.[] | select(startswith("--registry-"))'
  exit 0
fi

IDLE_CONNS="${1:?usage: proxy-registry-flags.sh <idle-conns> <retries> | show}"
RETRIES="${2:?usage: proxy-registry-flags.sh <idle-conns> <retries> | show}"

new_args="$(current_args | jq -c --arg idle "--registry-idle-conns=${IDLE_CONNS}" --arg retries "--registry-retries=${RETRIES}" \
  '[.[] | select((startswith("--registry-idle-conns=") or startswith("--registry-retries=")) | not)] + [$idle, $retries]')"

if [[ "$(current_args | jq -c .)" == "${new_args}" ]]; then
  echo "chunk-proxy already runs with ${IDLE_CONNS} idle connections and ${RETRIES} retries"
  exit 0
fi

kubectl -n kube-system patch ds/chunk-proxy --type=json \
  -p "[{\"op\":\"replace\",\"path\":\"/spec/template/spec/containers/0/args\",\"value\":${new_args}}]"
kubectl -n kube-system rollout status ds/chunk-proxy --timeout=300s
echo "chunk-proxy now runs with ${IDLE_CONNS} idle connections and ${RETRIES} retries"
