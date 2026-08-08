// Package samefilechain is a tiny evaluation control fixture.
// If path extraction misses Entry → Mid → SinkDB, do not trust other suite scores.
package samefilechain

// Entry is the labeled entry point for ctrl-same-file-chain.
func Entry() {
	Mid()
}

// Mid is the only intermediate on the control path.
func Mid() {
	SinkDB()
}

// SinkDB stands in for a database sink (no real I/O).
func SinkDB() {}
