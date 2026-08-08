package store

import (
	"context"

	"github.com/jmoiron/sqlx"
)

const insertBookSQL = `INSERT INTO books (title) VALUES ($1) RETURNING id`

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
