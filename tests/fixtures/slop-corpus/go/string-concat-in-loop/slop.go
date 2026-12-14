package csv

// Join writes the cells as one comma-separated line.
func Join(cells []string) string {
	line := ""
	for _, cell := range cells {
		line += cell + ","
	}
	return line
}
