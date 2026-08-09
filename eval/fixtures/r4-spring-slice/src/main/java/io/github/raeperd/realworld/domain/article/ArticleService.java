package io.github.raeperd.realworld.domain.article;

public class ArticleService {
    private final ArticleRepository articleRepository;

    public ArticleService(ArticleRepository articleRepository) {
        this.articleRepository = articleRepository;
    }

    public void createNewArticle() {
        articleRepository.save(null);
    }

    public void getArticleBySlug() {
    }

    public void deleteArticleBySlug() {
    }
}
