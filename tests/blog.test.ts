import assert from "node:assert/strict";
import test from "node:test";
import { listMarkdown, plain, questionsOf, youtubeId } from "@/lib/blog/articles";

test("plain() keeps the words and drops Markdown's marks", () => {
  assert.equal(plain("**2 %** sur [le fret](/tarifs), *sans* frais_de_dossier"), "2 % sur le fret, sans frais_de_dossier");
  assert.equal(plain("- un\n- deux"), "un deux");
});

test("a list block becomes a Markdown list", () => {
  assert.equal(listMarkdown("a\n\n b ", false), "- a\n- b");
  assert.equal(listMarkdown("a\nb", true), "1. a\n2. b");
});

test("only YouTube videos are played", () => {
  assert.equal(youtubeId("https://youtu.be/abcdefghijk?t=1"), "abcdefghijk");
  assert.equal(youtubeId("https://evil.example/watch?v=abcdefghijk"), "");
});

test("the questions of every FAQ block reach the structured data", () => {
  assert.deepEqual(
    questionsOf([{ type: "text", text: "x" }, { type: "faq", items: [{ q: "Combien ?", a: "**2 %**" }] }]),
    [{ question: "Combien ?", answer: "2 %" }],
  );
});
