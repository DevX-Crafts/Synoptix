import type { Metadata } from "next";
import { ThemeProvider } from "next-themes";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://devx-crafts.github.io/Synoptix/"),
  title: {
    default: "Synoptix — Open-Source Visual Data Intelligence",
    template: "%s · Synoptix",
  },
  description:
    "Synoptix transforms images and PDFs into structured, source-linked text, table and extraction data through a local-first engine.",
  keywords: ["Synoptix", "OCR", "PDF extraction", "table extraction", "visual data", "open source"],
  openGraph: {
    title: "Synoptix — Open-Source Visual Data Intelligence",
    description: "From pixels to structured, source-linked data.",
    type: "website",
    images: [{ url: "/assets/brand/synoptix-banner.svg", width: 1600, height: 500, alt: "Synoptix banner" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Synoptix — Open-Source Visual Data Intelligence",
    description: "Local-first visual document extraction.",
  },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
          {children}
        </ThemeProvider>
      </body>
    </html>
  );
}
