package repo

import (
	"github.com/repomagic/eval/fixtures/cross-package-chain/internal/db"
)

type Repository struct {
	q *db.Queries
}

func NewRepository(q *db.Queries) *Repository {
	return &Repository{q: q}
}

func (r *Repository) Insert() {
	r.q.InsertTask()
}
