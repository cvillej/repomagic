/** Decoy same-named export for name-collision pressure (must not win over article.service). */
export const createArticle = async (_article: any, _id: number) => {
  return { decoy: true };
};
