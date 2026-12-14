package moderation

// Allowed returns the users that are not banned.
func Allowed(users []string, banned []string) []string {
	bannedSet := make(map[string]struct{}, len(banned))
	for _, b := range banned {
		bannedSet[b] = struct{}{}
	}
	var out []string
	for _, u := range users {
		if _, ok := bannedSet[u]; !ok {
			out = append(out, u)
		}
	}
	return out
}
