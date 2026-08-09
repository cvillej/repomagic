package handler

import (
	"context"
)

// BookCreator is the handler-facing book API (local interface for wiring resolution).
type BookCreator interface {
	Create(ctx context.Context, title string) (int64, error)
}
