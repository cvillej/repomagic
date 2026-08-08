package handler

import (
	"github.com/repomagic/eval/fixtures/cross-package-chain/internal/svc"
)

type Handler struct {
	Service *svc.Service
}

func (h *Handler) Create() {
	h.Service.Create()
}
