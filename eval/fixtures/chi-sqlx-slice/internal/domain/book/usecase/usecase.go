package usecase

import (
	"context"
)

// BookUseCase orchestrates book operations.
type BookUseCase interface {
	Create(ctx context.Context, title string) (int64, error)
}

type bookUseCase struct {
	repo BookWriter
}

// NewBookUseCase wires the repository dependency.
func NewBookUseCase(repo BookWriter) *bookUseCase {
	return &bookUseCase{repo: repo}
}

func (u *bookUseCase) Create(ctx context.Context, title string) (int64, error) {
	return u.repo.Create(ctx, title)
}
