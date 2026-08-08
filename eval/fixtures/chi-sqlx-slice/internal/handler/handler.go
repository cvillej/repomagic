package handler

import (
	"net/http"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/store"
)

type Handler struct {
	store *store.Store
}

func NewHandler(s *store.Store) *Handler {
	return &Handler{store: s}
}

func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	_, _ = h.store.InsertBook(r.Context(), "title")
}
