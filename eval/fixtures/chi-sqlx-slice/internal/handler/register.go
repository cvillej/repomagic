package handler

import (
	"github.com/go-chi/chi/v5"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/store"
)

func RegisterRoutes(router chi.Router, db *store.Store) {
	h := NewHandler(db)
	router.Post("/api/v1/book", h.Create)
}
