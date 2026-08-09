package handler

import (
	"context"
	"net/http"
)

type Handler struct {
	books BookCreator
}

func NewHandler(books BookCreator) *Handler {
	return &Handler{books: books}
}

func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	_, _ = h.books.Create(r.Context(), "title")
}

// entBookCreate is a must_not pressure stub — not on the HTTP create path.
func entBookCreate(_ context.Context, _ string) error {
	return nil
}
