package main

import (
	"github.com/MarioCarrion/todo-api-microservice-example/internal/postgresql"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/rest"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/service"
)

func main() {
	repo := postgresql.NewTask(nil)
	svc := service.NewTask(repo)
	_ = rest.NewTaskHandler(svc)
}
