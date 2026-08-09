package handler

import (
	"github.com/go-chi/chi/v5"

	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/usecase"
)

func RegisterRoutes(router chi.Router, uc usecase.BookUseCase) {
	h := NewHandler(uc)
	router.Post("/api/v1/book", h.Create)
	router.Get("/api/v1/book/{bookID}", h.Get)
}
