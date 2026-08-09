package store

import (
	"context"

	"github.com/jmoiron/sqlx"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/usecase"
)

const insertBookSQL = `INSERT INTO books (title) VALUES ($1) RETURNING id`
const selectBookByIDSQL = `SELECT id, title FROM books WHERE id = $1`

type Store struct {
	db *sqlx.DB
}

func New(db *sqlx.DB) *Store {
	return &Store{db: db}
}

func (s *Store) InsertBook(ctx context.Context, title string) (int64, error) {
	var id int64
	err := s.db.QueryRowContext(ctx, insertBookSQL, title).Scan(&id)
	return id, err
}

func (s *Store) SelectBookByID(ctx context.Context, bookID int64) (*usecase.Book, error) {
	var book usecase.Book
	err := s.db.GetContext(ctx, &book, selectBookByIDSQL, bookID)
	if err != nil {
		return nil, err
	}
	return &book, nil
}
