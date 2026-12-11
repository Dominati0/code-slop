package config

import (
	"errors"
	"fmt"
	"os"
)

// Load reads the configuration file.
func Load(path string) ([]byte, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, errors.New(fmt.Sprintf("load config %s: %v", path, err))
	}
	return data, nil
}
