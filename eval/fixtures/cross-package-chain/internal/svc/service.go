package svc

import (
	"github.com/repomagic/eval/fixtures/cross-package-chain/internal/repo"
)

type Service struct {
	repository *repo.Repository
}

func NewService(repository *repo.Repository) *Service {
	return &Service{repository: repository}
}

func (s *Service) Create() {
	s.repository.Insert()
}
