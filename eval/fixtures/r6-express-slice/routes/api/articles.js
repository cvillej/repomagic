var router = require('express').Router();
var mongoose = require('mongoose');
var Article = mongoose.model('Article');
var auth = require('../auth');

router.post('/', auth.required, function postArticleHandler(req, res, next) {
  var article = new Article(req.body.article);
  return article.save().then(function () {
    return res.json({ article: article.toJSONFor(null) });
  }).catch(next);
});

router.delete('/:article', auth.required, function deleteArticleHandler(req, res, next) {
  return req.article.remove().then(function () {
    return res.sendStatus(204);
  }).catch(next);
});

module.exports = router;
