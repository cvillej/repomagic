package usecase

// Book is a persisted book record.
type Book struct {
	ID    int64  `db:"id"`
	Title string `db:"title"`
}
