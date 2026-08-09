package usecase

import (
	"context"
)

// BookUseCase orchestrates book operations.
type BookUseCase interface {
	Create(ctx context.Context, title string) (int64, error)
	Read(ctx context.Context, bookID int64) (*Book, error)
}

type bookUseCase struct {
	repo bookRepo
}

type bookRepo interface {
	BookWriter
	BookReader
}

// NewBookUseCase wires the repository dependency.
func NewBookUseCase(repo BookWriter) *bookUseCase {
	return &bookUseCase{repo: repo}
}

func (u *bookUseCase) Create(ctx context.Context, title string) (int64, error) {
	return u.repo.Create(ctx, title)
}

func (u *bookUseCase) Read(ctx context.Context, bookID int64) (*Book, error) {
	return u.repo.Read(ctx, bookID)
}
