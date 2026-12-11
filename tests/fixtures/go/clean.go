package report

import (
	"fmt"
	"os"
	"strings"
)

// IsAdmin reports whether the role is the administrator role.
func IsAdmin(role string) bool {
	return role == "admin"
}

// Report lists the names that are not banned, one per line.
func Report(names []string, banned []string) string {
	bannedSet := make(map[string]struct{}, len(banned))
	for _, b := range banned {
		bannedSet[b] = struct{}{}
	}
	var b strings.Builder
	for _, name := range names {
		if _, ok := bannedSet[name]; !ok {
			b.WriteString(name)
			b.WriteByte('\n')
		}
	}
	return b.String()
}

// Size returns the size of the file in bytes.
func Size(path string) (int64, error) {
	info, err := os.Stat(path)
	if err != nil {
		return 0, fmt.Errorf("stat %s: %w", path, err)
	}
	return info.Size(), nil
}
