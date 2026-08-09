package internal

import (
	"context"
	"fmt"

	"github.com/MarioCarrion/todo-api-microservice-example/internal/envvar"
	"github.com/jackc/pgx/v5/pgxpool"
)

// NewPostgreSQL opens a PostgreSQL pool using DATABASE_* keys from configuration.
func NewPostgreSQL(conf *envvar.Configuration) (*pgxpool.Pool, error) {
	host := conf.Get("DATABASE_HOST")
	port := conf.Get("DATABASE_PORT")
	user := conf.Get("DATABASE_USERNAME")
	password := conf.Get("DATABASE_PASSWORD")
	name := conf.Get("DATABASE_NAME")
	sslmode := conf.Get("DATABASE_SSLMODE")

	connString := fmt.Sprintf(
		"postgres://%s:%s@%s:%s/%s?sslmode=%s",
		user,
		password,
		host,
		port,
		name,
		sslmode,
	)

	pool, err := pgxpool.New(context.Background(), connString)
	if err != nil {
		return nil, err
	}
	if err := pool.Ping(context.Background()); err != nil {
		return nil, err
	}
	return pool, nil
}
