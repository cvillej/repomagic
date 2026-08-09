package envvar

import "os"

// Configuration holds environment-backed configuration values.
type Configuration struct {
	values map[string]string
}

// Load builds configuration from the environment.
func Load() *Configuration {
	return New()
}

// New returns an empty configuration wrapper.
func New() *Configuration {
	return &Configuration{values: map[string]string{}}
}

// Get returns a configuration value, falling back to os.Getenv.
func (c *Configuration) Get(key string) string {
	if value, ok := c.values[key]; ok {
		return value
	}
	return os.Getenv(key)
}
