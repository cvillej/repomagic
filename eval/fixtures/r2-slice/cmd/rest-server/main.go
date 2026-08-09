package main

import (
	cmdinternal "github.com/MarioCarrion/todo-api-microservice-example/cmd/internal"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/envvar"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/postgresql"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/rest"
	"github.com/MarioCarrion/todo-api-microservice-example/internal/service"
)

func run() error {
	conf := envvar.Load()
	pool, err := cmdinternal.NewPostgreSQL(conf)
	if err != nil {
		return err
	}
	defer pool.Close()
	return nil
}

func main() {
	repo := postgresql.NewTask(nil)
	svc := service.NewTask(repo)
	_ = rest.NewTaskHandler(svc)
	_ = run()
}
