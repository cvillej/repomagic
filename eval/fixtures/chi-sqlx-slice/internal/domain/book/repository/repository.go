package repository

import (
	"context"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/store"
)

// BookRepository persists books.
type BookRepository interface {
	Create(ctx context.Context, title string) (int64, error)
}

type bookRepository struct {
	store *store.Store
}

// NewBookRepository wires the sqlx store.
func NewBookRepository(s *store.Store) *bookRepository {
	return &bookRepository{store: s}
}

func (r *bookRepository) Create(ctx context.Context, title string) (int64, error) {
	return r.store.InsertBook(ctx, title)
}
