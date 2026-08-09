import prisma from '../../../prisma/prisma-client';

export const createArticle = async (article: any, id: number) => {
  return prisma.article.create({
    data: {
      title: article.title,
      description: article.description,
      body: article.body,
      authorId: id,
    },
  });
};

export const deleteArticle = async (slug: string, id: number) => {
  return prisma.article.delete({ where: { slug } });
};
