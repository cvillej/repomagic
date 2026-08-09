package usecase

import (
	"context"
)

// BookWriter persists books from the usecase layer.
type BookWriter interface {
	Create(ctx context.Context, title string) (int64, error)
}
