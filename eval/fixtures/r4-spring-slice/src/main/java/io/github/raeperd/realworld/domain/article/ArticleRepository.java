package io.github.raeperd.realworld.domain.article;

import org.springframework.data.repository.Repository;

public interface ArticleRepository extends Repository<Article, Long> {
    Article save(Article article);
}
