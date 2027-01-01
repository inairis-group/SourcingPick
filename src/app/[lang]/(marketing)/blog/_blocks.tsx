import { listMarkdown, plain, youtubeId, type Block, type Picture } from "@/lib/blog/articles";
import { SeoMarkdown } from "../_design/seo-markdown";
import { Video } from "./_video";

/** An article's blocks, in the type and colours of the site's long pages (seo-markdown.tsx). */

const LINE = "#DCE3F2";

export function Photo({ picture, caption, eager = false }: { picture: Picture; caption?: string; eager?: boolean }) {
  return (
    <figure style={{ margin: "32px 0 0" }}>
      <img src={picture.src} alt={picture.alt} width={picture.width} height={picture.height} loading={eager ? "eager" : "lazy"} style={{ display: "block", width: "auto", maxWidth: "100%", height: "auto", borderRadius: "24px", border: `1px solid ${LINE}` }} />
      {caption && <figcaption style={{ marginTop: "10px", fontSize: "14.5px", lineHeight: 1.5, color: "#4A5578" }}>{caption}</figcaption>}
    </figure>
  );
}

function BlockView({ block }: { block: Block }) {
  switch (block.type) {
    case "text":
      return <SeoMarkdown>{block.text}</SeoMarkdown>;
    case "title":
      return <SeoMarkdown>{`${block.level === 3 ? "###" : "##"} ${block.text.replace(/\s+/g, " ")}`}</SeoMarkdown>;
    case "list":
      return <SeoMarkdown>{listMarkdown(block.text, block.ordered)}</SeoMarkdown>;
    case "quote":
      return <SeoMarkdown>{[...block.text.split("\n"), ...(block.cite ? ["", `**${block.cite}**`] : [])].map((line) => `> ${line}`).join("\n")}</SeoMarkdown>;
    case "callout":
      return (
        <aside style={{ margin: "28px 0 0", padding: "4px 24px 22px", borderRadius: "20px", background: "#FFFFFF", border: `1px solid ${LINE}` }}>
          {block.title && <p style={{ margin: "18px 0 0", fontWeight: 600, fontSize: "18px", color: "#0E1A3D" }}>{block.title}</p>}
          <SeoMarkdown>{block.text}</SeoMarkdown>
        </aside>
      );
    case "image":
      return block.image && <Photo picture={block.image} caption={block.caption} />;
    case "gallery":
      return (
        <div style={{ margin: "32px 0 0", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(240px, 100%), 1fr))", gap: "16px" }}>
          {block.images.map((picture, index) => (
            <img key={index} src={picture.src} alt={picture.alt} width={picture.width} height={picture.height} loading="lazy" style={{ width: "100%", height: "auto", aspectRatio: "4 / 3", objectFit: "cover", borderRadius: "20px", border: `1px solid ${LINE}` }} />
          ))}
        </div>
      );
    case "image_text":
      return (
        <div style={{ margin: "32px 0 0", display: "flex", flexWrap: "wrap", flexDirection: block.side === "right" ? "row-reverse" : "row", gap: "28px", alignItems: "center" }}>
          {block.image && <img src={block.image.src} alt={block.image.alt} width={block.image.width} height={block.image.height} loading="lazy" style={{ flex: "1 1 280px", minWidth: 0, maxWidth: "100%", height: "auto", borderRadius: "24px", border: `1px solid ${LINE}` }} />}
          <div style={{ flex: "1 1 280px", minWidth: 0 }}><SeoMarkdown>{block.text}</SeoMarkdown></div>
        </div>
      );
    case "button": {
      const outside = /^https?:/i.test(block.href);
      return (
        <p style={{ margin: "28px 0 0" }}>
          <a href={block.href} {...(outside ? { target: "_blank", rel: "noopener noreferrer" } : {})} style={{ display: "inline-flex", alignItems: "center", minHeight: "44px", boxSizing: "border-box", padding: "16px 26px", borderRadius: "12px", fontWeight: 600, fontSize: "17px", background: "#155DFC", color: "#FFFFFF" }}>{block.text}</a>
        </p>
      );
    }
    case "video": {
      const id = youtubeId(block.href);
      return id ? <div style={{ margin: "32px 0 0" }}><Video id={id} title={block.caption || "vidéo SourcingPick"} /></div> : null;
    }
    case "faq":
      return <SeoMarkdown>{block.items.map(({ q, a }) => `### ${plain(q)}\n\n${a}`).join("\n\n")}</SeoMarkdown>;
  }
}

export function Blocks({ body }: { body: readonly Block[] }) {
  return body.map((block, index) => <BlockView key={index} block={block} />);
}
