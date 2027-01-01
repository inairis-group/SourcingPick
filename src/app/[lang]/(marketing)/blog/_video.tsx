"use client";

import { useState } from "react";

/** Nothing is asked of YouTube, no cookie either, before the reader presses play. */
export function Video({ id, title }: { id: string; title: string }) {
  const [playing, setPlaying] = useState(false);
  const frame = { width: "100%", aspectRatio: "16 / 9", border: 0, borderRadius: "24px", background: "#0B1433", display: "flex" } as const;
  if (playing) {
    return <iframe src={`https://www.youtube-nocookie.com/embed/${id}?autoplay=1`} title={title} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen style={frame} />;
  }
  return (
    <button type="button" onClick={() => setPlaying(true)} style={{ ...frame, flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "16px", padding: "24px", color: "#FFFFFF", font: "inherit", fontWeight: 600, fontSize: "17px", cursor: "pointer" }}>
      <span aria-hidden="true" style={{ display: "inline-flex", width: "72px", height: "72px", borderRadius: "50%", background: "#155DFC", alignItems: "center", justifyContent: "center" }}>
        <svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z" /></svg>
      </span>
      <span>Lire la vidéo : {title}</span>
      <span style={{ fontSize: "13.5px", fontWeight: 400, color: "#B8C4E6" }}>La vidéo est hébergée par YouTube.</span>
    </button>
  );
}
