package repository

import (
	"context"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/usecase"
	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/store"
)

// BookRepository persists books.
type BookRepository interface {
	Create(ctx context.Context, title string) (int64, error)
	Read(ctx context.Context, bookID int64) (*usecase.Book, error)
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

func (r *bookRepository) Read(ctx context.Context, bookID int64) (*usecase.Book, error) {
	return r.store.SelectBookByID(ctx, bookID)
}
