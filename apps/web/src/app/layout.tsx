import type { Metadata } from "next";
import { ThemeProvider } from "next-themes";
import { ToastProvider } from "@synoptix/ui";
import "./globals.css";

export const metadata: Metadata = {
  title: "Synoptix — Visual Data Intelligence",
  description:
    "Local-first visual data extraction workspace for images and PDFs. Extract text, tables and charts with full source evidence.",
  applicationName: "Synoptix",
  authors: [{ name: "Devx-Crafts" }],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="syn-root">
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
          <ToastProvider>{children}</ToastProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
