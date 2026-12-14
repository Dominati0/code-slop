package moderation

import "slices"

// Allowed returns the users that are not banned.
func Allowed(users []string, banned []string) []string {
	var out []string
	for _, u := range users {
		if !slices.Contains(banned, u) {
			out = append(out, u)
		}
	}
	return out
}
