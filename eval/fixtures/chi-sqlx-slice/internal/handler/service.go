package handler

import (
	"context"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/usecase"
)

// BookCreator is the handler-facing book create API (local interface for wiring resolution).
type BookCreator interface {
	Create(ctx context.Context, title string) (int64, error)
}

// BookReader is the handler-facing book read API (local interface for wiring resolution).
type BookReader interface {
	Read(ctx context.Context, bookID int64) (*usecase.Book, error)
}

// bookService is the combined handler-facing book API.
type bookService interface {
	BookCreator
	BookReader
}
