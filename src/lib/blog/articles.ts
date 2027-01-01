/**
 * The blog's articles. They are written in the administration, which is the
 * other application on this host (inairis-group/sourcingpick-site, « Site
 * internet › Articles »); this one only draws them. French only.
 *
 * While there is no published article, /blog answers 404 and nothing links to
 * it or lists it in the sitemap.
 */

export type Picture = { src: string; alt: string; width: number; height: number };

export type ArticleSummary = {
  slug: string;
  title: string;
  /** The introduction, Markdown. */
  summary: string;
  seoTitle: string;
  seoDescription: string;
  cover: Picture | null;
  publishedAt: string;
  updatedAt: string;
};

/** As src/lib/blog/model.ts of the other application saves them, pictures resolved. */
export type Block =
  | { type: "text"; text: string }
  | { type: "title"; text: string; level: 2 | 3 }
  | { type: "list"; text: string; ordered: boolean }
  | { type: "quote"; text: string; cite: string }
  | { type: "callout"; title: string; text: string }
  | { type: "image"; image: Picture | null; caption: string }
  | { type: "gallery"; images: Picture[] }
  | { type: "image_text"; image: Picture | null; text: string; side: "left" | "right" }
  | { type: "button"; text: string; href: string }
  | { type: "video"; href: string; caption: string }
  | { type: "faq"; items: { q: string; a: string }[] };

/** `preview`: a draft opened with its private link. */
export type Article = ArticleSummary & { body: Block[]; preview: boolean };

/** Both applications run on the same server; see docs/content/blog.md. */
const ORIGIN = process.env.CONTENT_API_URL || "http://127.0.0.1:3020";
const LIST = `${ORIGIN}/contenu/articles`;
/** Seconds before a published change shows. */
const FRESH = 60;

/** Throws when the other application does not answer: a page in error is asked for again later, a 404 is dropped by Google. */
export async function articles(): Promise<ArticleSummary[]> {
  const response = await fetch(LIST, { next: { revalidate: FRESH }, signal: AbortSignal.timeout(4000) });
  // A version of the other application without the blog.
  if (response.status === 404) return [];
  if (!response.ok) throw new Error(`Blog : la liste des articles répond ${response.status}.`);
  return ((await response.json()) as { articles: ArticleSummary[] }).articles;
}

/** The article at this address, the address it moved to, or null. */
export async function article(slug: string, previewKey = ""): Promise<{ article: Article } | { movedTo: string } | null> {
  const query = new URLSearchParams({ adresse: slug, ...(previewKey ? { apercu: previewKey } : {}) });
  const response = await fetch(`${LIST}?${query}`, {
    ...(previewKey ? { cache: "no-store" as const } : { next: { revalidate: FRESH } }),
    signal: AbortSignal.timeout(4000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Blog : l’article répond ${response.status}.`);
  return (await response.json()) as { article: Article } | { movedTo: string };
}

/** The questions of every FAQ block, for the structured data. */
export function questionsOf(body: readonly Block[]) {
  return body.flatMap((block) => (block.type === "faq" ? block.items.map(({ q, a }) => ({ question: q, answer: plain(a) })) : []));
}

/** Markdown's marks taken out: "**2 %** sur [le fret](/tarifs)" → "2 % sur le fret". */
export function plain(markdown: string) {
  return markdown
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/(\*\*|__|`)/g, "")
    .replace(/(^|\s)[*_](\S(?:[^*_]*\S)?)[*_](?=\W|$)/g, "$1$2")
    .replace(/^\s*(?:#{1,6}|>|[-*])\s+/gm, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** A list block as Markdown, one point per line. */
export function listMarkdown(text: string, ordered: boolean) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, index) => (ordered ? `${index + 1}. ${line}` : `- ${line}`))
    .join("\n");
}

export function youtubeId(href: string) {
  return /^https:\/\/(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?(?:\S*&)?v=|shorts\/|live\/)|youtu\.be\/)([\w-]{11})(?![\w-])/.exec(href.trim())?.[1] ?? "";
}

export const longDate = (iso: string) => new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris" }).format(new Date(iso));
