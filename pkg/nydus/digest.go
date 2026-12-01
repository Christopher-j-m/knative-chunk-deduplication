package nydus

import (
	"encoding/hex"

	"lukechampine.com/blake3"
)

// returns true if the given data matches the digest, else false
func MatchesChunkDigest(data []byte, digest string) bool {
	sum := blake3.Sum256(data)
	return hex.EncodeToString(sum[:]) == digest
}
