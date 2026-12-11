package csv

import "strings"

// Join writes the cells as one comma-separated line.
func Join(cells []string) string {
	var b strings.Builder
	for _, cell := range cells {
		b.WriteString(cell)
		b.WriteByte(',')
	}
	return b.String()
}
