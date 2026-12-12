#!/usr/bin/env node
// Where each `npm audit` finding comes from: for every vulnerable package, the
// dependencies of this project that pull it in (read from `npm explain`), and
// whether only development tools need it. Run from the app's folder:
//
//   npm run audit:origine
//
// On the VPS, NODE_ENV=production makes `npm audit` leave the development
// tools out, so the list there is what the running site actually ships.
import { execFileSync } from "node:child_process";

function npm(args) {
  try {
    return execFileSync("npm", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
  } catch (error) {
    // `npm audit` exits 1 when it finds something; its report is still on stdout.
    return error.stdout ?? "";
  }
}

const report = JSON.parse(npm(["audit", "--json"]) || "{}");
const found = Object.entries(report.vulnerabilities ?? {});
const rank = { critical: 0, high: 1, moderate: 2, low: 3, info: 4 };
found.sort((a, b) => rank[a[1].severity] - rank[b[1].severity]);

if (found.length === 0) {
  console.log("Aucune vulnérabilité signalée par npm audit.");
  process.exit(0);
}

for (const [name, finding] of found) {
  const roots = [
    ...new Set(
      npm(["explain", name])
        .split("\n")
        .filter((line) => line.includes("from the root project"))
        .map((line) => line.trim().replace(/@"[^"]*" from the root project/, "")),
    ),
  ];
  const devOnly = roots.length > 0 && roots.every((root) => root.startsWith("dev "));
  const advisory = finding.via.find((via) => typeof via === "object");
  const problem = advisory ? advisory.title : `à cause de ${finding.via.join(", ")}`;
  console.log(finding.severity.toUpperCase().padEnd(9) + name);
  console.log(
    `   vient de : ${roots.join(", ") || "(dépendance indirecte)"}` +
      (devOnly ? "   → outil de développement, pas en production" : ""),
  );
  console.log(`   problème : ${problem}`);
}

const counts = report.metadata?.vulnerabilities ?? {};
console.log(
  `\nTotal : ${counts.total ?? found.length} (critique ${counts.critical ?? 0}, ` +
    `élevée ${counts.high ?? 0}, moyenne ${counts.moderate ?? 0}, faible ${counts.low ?? 0})`,
);
