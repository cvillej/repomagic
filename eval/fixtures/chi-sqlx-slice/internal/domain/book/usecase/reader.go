package usecase

import (
	"context"
)

// BookReader loads books from the usecase layer.
type BookReader interface {
	Read(ctx context.Context, bookID int64) (*Book, error)
}
