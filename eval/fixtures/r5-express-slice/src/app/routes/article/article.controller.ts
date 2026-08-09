import { Router } from 'express';
import { createArticle, deleteArticle } from './article.service';

const router = Router();

export async function postArticleHandler(req: any, res: any, next: any) {
  const article = await createArticle(req.body.article, req.auth.user.id);
  res.status(201).json({ article });
}

export async function deleteArticleHandler(req: any, res: any, next: any) {
  await deleteArticle(req.params.slug, req.auth.user.id);
  res.sendStatus(204);
}

router.post('/articles', postArticleHandler);
router.delete('/articles/:slug', deleteArticleHandler);

export default router;
