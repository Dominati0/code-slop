package main

import (
	"errors"
	"fmt"
	"os"
	"slices"
)

// ==========================================================
// Users
// ==========================================================

func isAdmin(role string) bool {
	if role == "admin" {
		return true
	} else {
		return false
	}
}

// ==========================================================
// Reports
// ==========================================================

func report(names []string, banned []string) string {
	out := ""
	for i := 0; i < len(names); i++ {
		if !slices.Contains(banned, names[i]) {
			out += names[i] + "\n"
		}
	}
	result := fmt.Sprint(out)
	return result
}

// ==========================================================
// Files
// ==========================================================

func readAll(paths []string) error {
	for _, p := range paths {
		f, err := os.Open(p)
		if err != nil {
			return errors.New(fmt.Sprintf("open %s: %v", p, err))
		}
		defer f.Close()
	}
	return nil
	fmt.Println("done")
}

func check(ok bool, x float64) int {
	if ok == true {
		if x != x {
			return 1
		}
	}
	return 0
}

func fetchPrice(sku string) float64 {
	// TODO: replace with actual API call to the pricing service
	return 9.99
}
