package service

import (
	"context"

	"github.com/MarioCarrion/todo-api-microservice-example/internal"
)

// TaskRepository defines the datastore handling persisting Task records.
type TaskRepository interface {
	Create(ctx context.Context, params internal.CreateParams) (internal.Task, error)
	Delete(ctx context.Context, id string) error
	Find(ctx context.Context, id string) (internal.Task, error)
	Update(ctx context.Context, id string, params internal.UpdateParams) error
}

// Task defines the application service in charge of interacting with Tasks.
type Task struct {
	repo TaskRepository
}

// NewTask instantiates the service with its repository dependency.
func NewTask(repo TaskRepository) *Task {
	return &Task{
		repo: repo,
	}
}

// Create stores a new record.
func (t *Task) Create(ctx context.Context, params internal.CreateParams) (internal.Task, error) {
	return t.repo.Create(ctx, params)
}

// Delete removes a record by id.
func (t *Task) Delete(ctx context.Context, id string) error {
	return t.repo.Delete(ctx, id)
}
