import { notFound, permanentRedirect } from "next/navigation";
import type { Metadata } from "next";
import { article as readArticle, longDate, questionsOf } from "@/lib/blog/articles";
import { sitePath } from "@/lib/i18n/site-paths";
import { pageAlternates } from "@/lib/seo/alternates";
import { blogPostingJsonLd, faqJsonLd, JsonLd } from "@/lib/seo/structured-data";
import { SeoArticle } from "../../_design/seo-article";
import { Blocks, Photo } from "../_blocks";

/**
 * /blog/<slug> — one article. French only. `?apercu=<key>` opens a draft for
 * whoever has its private link; search engines are kept out of it.
 */

type Props = PageProps<"/[lang]/blog/[slug]">;

async function load({ params, searchParams }: Props) {
  const [{ lang, slug }, { apercu }] = await Promise.all([params, searchParams]);
  if (lang !== "fr") return null;
  return readArticle(slug, typeof apercu === "string" ? apercu : "");
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const found = await load(props);
  if (!found || "movedTo" in found) return {};
  const { article } = found;
  const path = `/blog/${article.slug}`;
  return {
    title: { absolute: article.seoTitle },
    description: article.seoDescription,
    alternates: pageAlternates("fr", path, ["fr"]),
    ...(article.preview ? { robots: { index: false, follow: false } } : {}),
    openGraph: {
      type: "article",
      siteName: "SourcingPick",
      locale: "fr_FR",
      url: sitePath("fr", path),
      title: article.title,
      description: article.seoDescription,
      ...(article.publishedAt ? { publishedTime: article.publishedAt, modifiedTime: article.updatedAt } : {}),
      images: [article.cover ? { url: article.cover.src, width: article.cover.width, height: article.cover.height, alt: article.cover.alt } : { url: "/og.png", width: 1200, height: 630 }],
    },
  };
}

export default async function BlogArticlePage(props: Props) {
  const found = await load(props);
  if (!found) notFound();
  if ("movedTo" in found) permanentRedirect(sitePath("fr", `/blog/${found.movedTo}`));
  const { article } = found;
  const questions = questionsOf(article.body);
  return (
    <>
      {!article.preview && <JsonLd data={[blogPostingJsonLd(article), ...(questions.length ? [faqJsonLd(questions)] : [])]} />}
      {article.preview && (
        <p role="status" style={{ margin: 0, padding: "12px var(--sp-gutter, 120px)", background: "#FFF4D8", color: "#8A5A00", fontWeight: 600, fontSize: "15px" }}>
          Aperçu : cet article n’est pas encore publié.
        </p>
      )}
      <SeoArticle lang="fr" eyebrow={article.publishedAt ? longDate(article.publishedAt) : "Brouillon"} back={{ href: sitePath("fr", "/blog"), label: "Blog" }} h1={article.title} lead={article.summary}>
        {article.cover && <Photo picture={article.cover} eager />}
        <Blocks body={article.body} />
      </SeoArticle>
    </>
  );
}
