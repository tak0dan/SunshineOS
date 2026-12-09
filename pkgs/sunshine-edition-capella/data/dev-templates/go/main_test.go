package main

import "testing"

func TestTruth(t *testing.T) {
	if !true {
		t.Fatal("unreachable")
	}
}
