import Link from "next/link";
import { articles } from "@/lib/blog/articles";
import type { Locale } from "@/lib/i18n/config";
import { sitePath } from "@/lib/i18n/site-paths";

/** The footer's link to the blog: in French, and only once an article is published. Never in the way of the page. */
export async function BlogLink({ lang }: { lang: Locale }) {
  if (lang !== "fr") return null;
  const published = await articles().catch(() => []);
  if (!published.length) return null;
  return (
    <Link href={sitePath(lang, "/blog")} style={{ color: "#C3CDEB", fontSize: "15px" }}>
      Blog
    </Link>
  );
}
