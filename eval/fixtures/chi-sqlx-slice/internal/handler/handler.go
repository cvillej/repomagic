package handler

import (
	"context"
	"net/http"
	"strconv"

	"github.com/go-chi/chi/v5"
)

type Handler struct {
	books bookService
}

func NewHandler(books bookService) *Handler {
	return &Handler{books: books}
}

func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	_, _ = h.books.Create(r.Context(), "title")
}

func (h *Handler) Get(w http.ResponseWriter, r *http.Request) {
	bookID, _ := strconv.ParseInt(chi.URLParam(r, "bookID"), 10, 64)
	_, _ = h.books.Read(r.Context(), bookID)
}

// entBookCreate is a must_not pressure stub — not on the HTTP create path.
func entBookCreate(_ context.Context, _ string) error {
	return nil
}
