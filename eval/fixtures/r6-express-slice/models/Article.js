var mongoose = require('mongoose');

var ArticleSchema = new mongoose.Schema({
  slug: String,
  title: String,
  description: String,
  body: String,
  author: { type: mongoose.Schema.Types.ObjectId, ref: 'User' },
});

ArticleSchema.methods.toJSONFor = function (_user) {
  return { slug: this.slug, title: this.title };
};

mongoose.model('Article', ArticleSchema);
