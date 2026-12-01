package server

type Option func(*handlerSettings)

type handlerSettings struct {
	checkDigests bool // Deny storing a chunk with bytes that do not hash to its name (to avoid cache poisoning)
}

// Enable the digest check for this handler, so it will reject any chunk that does not match its name
func WithDigestCheck() Option {
	return func(settings *handlerSettings) { settings.checkDigests = true }
}
