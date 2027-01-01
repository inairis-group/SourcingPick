# Le blog

Les articles s'écrivent dans l'administration de sourcingpick.com, « Site
internet › Articles » (dépôt `inairis-group/sourcingpick-site`, `src/lib/blog`).
Ce dépôt-ci ne fait que les afficher, en français : `/blog` et `/blog/<adresse>`.

Tant qu'aucun article n'est publié, `/blog` répond 404, n'est lié nulle part et
n'est pas dans le sitemap. Dès le premier, le lien « Blog » paraît en pied de
page et l'article entre dans le sitemap.

## Comment les articles arrivent ici

`src/lib/blog/articles.ts` lit `http://127.0.0.1:3020/contenu/articles`, l'autre
application du même serveur (`CONTENT_API_URL` pour une autre adresse). Une
modification publiée paraît en une minute environ. Les images sont servies par
l'autre application sous `/contenu/images/…` ; nginx lui envoie déjà ces adresses.

Si l'autre application ne répond pas, la page du blog est en erreur et non en
404, pour que Google ne retire pas l'article.

## Avant de publier

- Liens internes : utiliser les adresses françaises (`/services`, `/tarifs`,
  `/entrepot`, `/demande` pour un devis).
- Pas d'adresse d'entrepôt tant que le déménagement n'est pas terminé.
- Les encadrés « Ce que nous voyons sur le terrain » doivent raconter de vrais
  cas : un article ne doit pas inventer d'anecdote.
