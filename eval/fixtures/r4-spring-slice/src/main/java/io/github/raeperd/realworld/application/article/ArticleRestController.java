package io.github.raeperd.realworld.application.article;

import io.github.raeperd.realworld.domain.article.ArticleService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ArticleRestController {
    private final ArticleService articleService;

    public ArticleRestController(ArticleService articleService) {
        this.articleService = articleService;
    }

    @PostMapping("/articles")
    public void postArticle() {
        articleService.createNewArticle();
    }

    @GetMapping("/articles/{slug}")
    public void getArticleBySlug() {
        articleService.getArticleBySlug();
    }

    public void deleteArticleBySlug() {
        articleService.deleteArticleBySlug();
    }
}
