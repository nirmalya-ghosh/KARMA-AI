import type { Metadata } from "next";
import {
  Inter,
  JetBrains_Mono,
  Manrope,
  Noto_Sans_Bengali,
  Noto_Sans_Devanagari,
  Noto_Sans_Oriya,
} from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const manrope = Manrope({ subsets: ["latin"], variable: "--font-manrope" });
const jetbrains = JetBrains_Mono({ subsets: ["latin"], variable: "--font-jetbrains" });
const notoBn = Noto_Sans_Bengali({ subsets: ["bengali"], weight: ["400", "600"], variable: "--font-noto-bn" });
const notoDeva = Noto_Sans_Devanagari({ subsets: ["devanagari"], weight: ["400", "600"], variable: "--font-noto-hi" });
const notoOr = Noto_Sans_Oriya({ subsets: ["oriya"], weight: ["400", "600"], variable: "--font-noto-or" });

export const metadata: Metadata = {
  title: "KARMA AI — Field Task Reality Check Copilot",
  description:
    "Knowledge-Assisted Reality and Multimodal Assessment. Voice-first multilingual field intelligence with deterministic validation and evidence provenance.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${inter.variable} ${manrope.variable} ${jetbrains.variable} ${notoBn.variable} ${notoDeva.variable} ${notoOr.variable}`}
    >
      <body className="min-h-screen bg-[var(--bg-primary)] text-[var(--text-primary)] antialiased">
        {children}
      </body>
    </html>
  );
}
