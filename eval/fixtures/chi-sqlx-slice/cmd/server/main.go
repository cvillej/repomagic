package main

import (
	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/repository"
	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/domain/book/usecase"
	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/handler"
	"github.com/repomagic/eval/fixtures/chi-sqlx-slice/internal/store"
)

func main() {
	s := store.New(nil)
	repo := repository.NewBookRepository(s)
	uc := usecase.NewBookUseCase(repo)
	_ = handler.NewHandler(uc)
}
