package simulation

import "strconv"

// Writer for building the csv rows of simulation results

// summary labels to recognize what run this rows refer to
type RunLabel struct {
	Trace       string // which traces were used
	WorkingSets string // what set of images were used
	Policy      string // ... eviction were used
	MapStrategy string // how each function is pared with one of our images
	Placement   string // pod placement strat
}

// simulation result headers
func ResultHeader() []string {
	return []string{
		"trace", "working_sets", "policy", "capacity_bytes", "nodes",
		"keepalive_ms", "concurrency", "map_strategy", "placement",
		"cluster_cache", "registry_chunk_ms", "cache_chunk_ms", "seed",
		"invocations", "cold_starts", "seed_cold_starts", "warm_starts",
		"local_bytes", "cluster_hit_bytes", "registry_bytes",
		"cluster_hit_rate_bytes", "evictions", "peak_stored_bytes",
		"nodes_used", "registry_requests", "peak_cache_rps",
	}
}

// format the simulations results to a single csv row
// also calculates the cluster hit rate based on the simulation result (since we have everything we need for it)
// for data that wasnt already present on the node
func ResultRow(label RunLabel, cfg Config, capacity uint64, simulationResult Result) []string {
	eligible := simulationResult.ClusterHitBytes + simulationResult.RegistryBytes
	rate := 0.0
	if eligible > 0 {
		rate = float64(simulationResult.ClusterHitBytes) / float64(eligible)
	}

	registryChunkMs, cacheChunkMs := costColumns(cfg)

	return []string{
		label.Trace,
		label.WorkingSets,
		label.Policy,
		strconv.FormatUint(capacity, 10),
		strconv.Itoa(cfg.Nodes),
		strconv.FormatInt(cfg.KeepAliveMs, 10),
		strconv.Itoa(cfg.Concurrency),
		label.MapStrategy,
		label.Placement,
		clusterCacheColumn(cfg),
		registryChunkMs,
		cacheChunkMs,
		strconv.FormatInt(cfg.Seed, 10),
		strconv.Itoa(simulationResult.Invocations),
		strconv.Itoa(simulationResult.ColdStarts),
		strconv.Itoa(simulationResult.SeedColdStarts),
		strconv.Itoa(simulationResult.WarmStarts),
		strconv.FormatUint(simulationResult.LocalBytes, 10),
		strconv.FormatUint(simulationResult.ClusterHitBytes, 10),
		strconv.FormatUint(simulationResult.RegistryBytes, 10),
		strconv.FormatFloat(rate, 'f', 4, 64),
		strconv.Itoa(simulationResult.Evictions),
		strconv.FormatUint(simulationResult.PeakStoredBytes, 10),
		strconv.Itoa(simulationResult.NodesUsed),
		strconv.Itoa(simulationResult.RegistryRequests()),
		strconv.Itoa(simulationResult.PeakCacheRPS),
	}
}

func clusterCacheColumn(cfg Config) string {
	if cfg.NoClusterCache {
		return "no"
	}
	return "yes"
}

func costColumns(cfg Config) (string, string) {
	if cfg.Cost == nil {
		return "", ""
	}
	return strconv.FormatFloat(cfg.Cost.RegistryChunkMs, 'f', -1, 64),
		strconv.FormatFloat(cfg.Cost.CacheChunkMs, 'f', -1, 64)
}
