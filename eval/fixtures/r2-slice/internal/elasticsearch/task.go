// Package elasticsearch is a minimal stub for name-collision pressure in eval.
package elasticsearch

import (
	"context"

	"github.com/MarioCarrion/todo-api-microservice-example/internal"
)

// Task represents an elasticsearch-backed task store (stub).
type Task struct{}

// Create indexes a task document (stub — wrong backend for R2 create path).
func (t *Task) Create(ctx context.Context, params internal.CreateParams) (internal.Task, error) {
	return internal.Task{}, nil
}
